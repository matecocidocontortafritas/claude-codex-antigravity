#!/usr/bin/env python3
"""Puente entre Claude Code y los CLI oficiales de Codex y Antigravity (Gemini).

  puente.py cuota                                      cuota disponible de cada agente
  puente.py revisar AGENTE --pedido F --cd CARPETA     el agente lee y opina
  puente.py hacer   AGENTE --pedido F --cd CARPETA     el agente edita la carpeta (exige git limpio)

AGENTE es `codex` o `gemini`. Solo usa la biblioteca estándar de Python (3.9 o superior).

Imprime una línea JSON con el resultado y después la respuesta del agente.
Códigos de salida: 0 bien · 1 falló o no respondió · 3 sin cuota · 4 falta iniciar sesión ·
5 el repo no está limpio · 124 se pasó del tiempo · 127 el CLI no está instalado.
"""
import argparse
import json
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from datetime import datetime
from pathlib import Path

PROGRAMAS = {"codex": "codex", "gemini": "agy"}
LOGIN = {"codex": ["codex", "login", "status"], "gemini": ["agy", "login", "--status"]}

SOLO_LECTURA = """Esta es una revisión de solo lectura. No crees ni modifiques archivos, y no le pases el trabajo a otro agente.
Si una acción está bloqueada, seguí sin ella: usá tus herramientas para leer y buscar archivos.
Contestá directamente con la revisión completa, sin pedir que te aprueben un plan.

"""
TRABAJO = """Hacé solo lo que pide este encargo, dentro de esta carpeta. No hagas commits ni le pases el trabajo a otro agente.
Al terminar, contá qué cambiaste, qué probaste y qué quedó sin hacer.

"""


class Salir(Exception):
    def __init__(self, codigo, mensaje):
        super().__init__(mensaje)
        self.codigo = codigo


def correr(cmd, **opciones):
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", **opciones)


def programa(agente):
    ruta = shutil.which(PROGRAMAS[agente])
    if not ruta:
        raise Salir(127, f"No encontré `{PROGRAMAS[agente]}`. Hay que instalarlo.")
    return ruta


# ---------- cuota ----------

def cuota_codex():
    """Le pregunta la cuota a `codex app-server`, por su protocolo JSON-RPC (OpenAI lo marca como experimental)."""
    proceso = subprocess.Popen([programa("codex"), "app-server"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                               stderr=subprocess.DEVNULL, text=True, encoding="utf-8")
    reloj = threading.Timer(30, proceso.kill)
    reloj.start()

    def enviar(mensaje):
        proceso.stdin.write(json.dumps(mensaje) + "\n")
        proceso.stdin.flush()

    try:
        enviar({"id": 1, "method": "initialize", "params": {"clientInfo": {"name": "equipo-ia", "version": "0.1.0"}}})
        for linea in proceso.stdout:
            mensaje = json.loads(linea)
            if mensaje.get("id") == 1:
                enviar({"method": "initialized"})
                enviar({"id": 2, "method": "account/rateLimits/read"})
            elif mensaje.get("id") == 2:
                limites = mensaje["result"]["rateLimits"]
                return [{"limite": duracion(v.get("windowDurationMins")), "usado": v["usedPercent"],
                         "renueva": fecha(v.get("resetsAt"))}
                        for v in (limites.get("primary"), limites.get("secondary")) if v]
        raise ValueError("Codex cerró sin contestar")
    finally:
        reloj.cancel()
        proceso.kill()
        proceso.wait()
        proceso.stdin.close()
        proceso.stdout.close()


def cuota_gemini():
    datos = json.loads(correr([programa("gemini"), "usage", "--json"], timeout=60).stdout)
    return [{"limite": f"{grupo['name']}, {b.get('window') or b['name']}",
             "usado": round((1 - b["remaining_fraction"]) * 100, 1), "renueva": b.get("reset_time")}
            for grupo in datos["command"]["data"]["groups"] for b in grupo["buckets"]]


def duracion(minutos):
    return {300: "5 horas", 10080: "semanal"}.get(minutos, f"{minutos} minutos")


def fecha(segundos):
    return datetime.fromtimestamp(segundos).astimezone().isoformat(timespec="minutes") if segundos else None


def cuota(agente):
    """Lista de límites, o None si no se pudo averiguar. No saber la cuota no frena el trabajo."""
    try:
        return {"codex": cuota_codex, "gemini": cuota_gemini}[agente]()
    except Salir:
        raise
    except (OSError, ValueError, KeyError, TypeError, AttributeError, subprocess.TimeoutExpired):
        return None


# ---------- git ----------

def git(carpeta, *args):
    r = subprocess.run(["git", "-C", str(carpeta), *args], capture_output=True)
    return r.stdout if r.returncode == 0 else None


def foto(carpeta):
    """Estado del repo para comparar antes y después, o None si no es un repo con al menos un commit."""
    commit = git(carpeta, "rev-parse", "HEAD")
    if commit is None:
        return None
    raiz = Path(git(carpeta, "rev-parse", "--show-toplevel").decode().strip())
    nuevos = {}
    for nombre in git(raiz, "ls-files", "--others", "--exclude-standard", "-z").decode(errors="surrogateescape").split("\0"):
        if nombre:
            nuevos[nombre] = git(raiz, "hash-object", "--", nombre)
    return {"commit": commit, "estado": git(raiz, "status", "--porcelain", "-uall"),
            "diff": git(raiz, "diff", "HEAD"), "nuevos": nuevos}


# ---------- agentes ----------

def correr_codex(modo, pedido, carpeta, a, log):
    salida = log.with_suffix(".md")
    cmd = [programa("codex"), "exec", "--sandbox", "workspace-write" if modo == "hacer" else "read-only",
           "--skip-git-repo-check", "-C", str(carpeta), "-o", str(salida)]
    if a.modelo:
        cmd += ["-m", a.modelo]
    if a.esfuerzo:
        cmd += ["--effort", a.esfuerzo]
    r = correr([*cmd, "-"], input=pedido, cwd=carpeta, timeout=a.timeout)
    log.write_text(f"{r.stdout}\n--- stderr ---\n{r.stderr}", encoding="utf-8")
    respuesta = salida.read_text(encoding="utf-8") if salida.exists() else ""
    # El detalle queda en el log; solo se muestra el final si algo falló.
    return r.returncode, respuesta, r.stderr.strip()[-1500:] if r.returncode else ""


def correr_gemini(modo, pedido, carpeta, a, log):
    cmd = [programa("gemini"), "-p", pedido, "--output-format", "json", "--sandbox",
           "--mode", "accept-edits" if modo == "hacer" else "plan"]
    if modo == "hacer":
        # Corre comandos solo dentro del sandbox. Lo que quede afuera se niega.
        cmd += ["--settings", json.dumps({"toolPermission": "proceed-in-sandbox"})]
    if a.modelo:
        cmd += ["--model", a.modelo]
    r = correr(cmd, cwd=carpeta, stdin=subprocess.DEVNULL, timeout=a.timeout)
    log.write_text(f"{r.stdout}\n--- stderr ---\n{r.stderr}", encoding="utf-8")
    try:
        datos = json.loads(r.stdout)
        respuesta, estado, error = datos.get("response") or "", datos.get("status"), datos.get("error")
    except (ValueError, AttributeError):
        respuesta, estado, error = "", None, None
    rc = r.returncode or (0 if estado == "SUCCESS" else 1)
    # agy puede terminar con 0 aunque haya negado acciones: por eso los avisos se muestran siempre.
    return rc, respuesta, "\n".join(str(t) for t in (error, r.stderr.strip()[-1500:]) if t)


def trabajar(a):
    programa(a.agente)
    if not a.cd.is_dir():
        raise Salir(1, f"No existe la carpeta {a.cd}.")
    if correr(LOGIN[a.agente], timeout=60).returncode != 0:
        raise Salir(4, f"Falta iniciar sesión: la persona tiene que correr `{PROGRAMAS[a.agente]} login`.")
    carpeta = a.cd.resolve()
    antes = foto(carpeta)
    if a.modo == "hacer" and (antes is None or antes["estado"]):
        raise Salir(5, "`hacer` necesita un repo git con al menos un commit y sin cambios pendientes.")
    agotados = [v for v in cuota(a.agente) or [] if v["usado"] >= a.tope]
    if agotados:
        raise Salir(3, f"Sin cuota en {a.agente}: {json.dumps(agotados, ensure_ascii=False)}")

    pedido = (TRABAJO if a.modo == "hacer" else SOLO_LECTURA) + a.pedido.read_text(encoding="utf-8")
    log = Path(tempfile.mkdtemp(prefix=f"equipo-ia-{a.agente}-")) / f"{a.modo}.log"
    inicio = time.monotonic()
    try:
        rc, respuesta, avisos = {"codex": correr_codex, "gemini": correr_gemini}[a.agente](a.modo, pedido, carpeta, a, log)
    except subprocess.TimeoutExpired:
        rc, respuesta, avisos = 124, "", f"Se pasó de {a.timeout} segundos."
    if rc == 0 and not respuesta.strip():
        rc = 1
    print(json.dumps({"rc": rc, "agente": a.agente, "modo": a.modo, "segundos": round(time.monotonic() - inicio, 1),
                      "cambio_el_repo": None if antes is None else antes != foto(carpeta),
                      "avisos": avisos, "log": str(log)}, ensure_ascii=False))
    print(f"----- respuesta de {a.agente} -----")
    print(respuesta or f"(sin respuesta; mirá el log: {log})")
    return rc


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    modos = ap.add_subparsers(dest="modo", required=True)
    modos.add_parser("cuota", help="cuota disponible de cada agente")
    for modo in ("revisar", "hacer"):
        p = modos.add_parser(modo)
        p.add_argument("agente", choices=list(PROGRAMAS))
        p.add_argument("--pedido", type=Path, required=True, help="archivo de texto con el pedido")
        p.add_argument("--cd", type=Path, required=True, help="carpeta del proyecto")
        p.add_argument("--modelo", help="por omisión, el que tenga configurado cada CLI")
        p.add_argument("--esfuerzo", help="solo Codex: low, medium, high…")
        p.add_argument("--tope", type=float, default=100, help="%% usado a partir del cual no arranca (100 = usar todo)")
        p.add_argument("--timeout", type=int, default=3600, help="segundos")
    a = ap.parse_args()
    try:
        if a.modo == "cuota":
            for agente in PROGRAMAS:
                try:
                    print(json.dumps({"agente": agente, "limites": cuota(agente)}, ensure_ascii=False))
                except Salir as e:
                    print(json.dumps({"agente": agente, "error": str(e)}, ensure_ascii=False))
            return 0
        return trabajar(a)
    except Salir as e:
        print(e, file=sys.stderr)
        return e.codigo
    except (OSError, subprocess.TimeoutExpired) as e:
        print(f"{type(e).__name__}: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
