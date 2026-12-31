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
import hashlib
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
from datetime import datetime
from pathlib import Path

PROGRAMAS = {"codex": "codex", "gemini": "agy"}
LOGIN = {"codex": ["login", "status"], "gemini": ["login", "--status"]}
# La app de ChatGPT para Mac trae Codex adentro, pero no lo agrega al PATH.
CODEX_EN_APP = "/Applications/ChatGPT.app/Contents/Resources/codex-cli/bin"

SOLO_LECTURA = """Esta es una revisión de solo lectura. No crees ni modifiques archivos, y no le pases el trabajo a otro agente.
Contestá directamente con la revisión completa, sin pedir que te aprueben un plan.

"""
# agy corta la respuesta si intenta usar la terminal en modo plan.
SIN_TERMINAL = """No ejecutes comandos de terminal: están bloqueados y cortan la respuesta. Usá solo tus herramientas para ver y buscar archivos.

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


def matar(proceso):
    """Cierra el proceso y los que haya abierto (en Windows, solo el proceso)."""
    if hasattr(os, "killpg"):
        try:
            os.killpg(proceso.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass
    proceso.kill()


def programa(agente):
    ruta = shutil.which(PROGRAMAS[agente])
    if not ruta and agente == "codex":
        ruta = shutil.which("codex", path=CODEX_EN_APP)
    if not ruta:
        raise Salir(127, f"No encontré `{PROGRAMAS[agente]}`. Hay que instalarlo.")
    return ruta


# ---------- cuota ----------

def cuota_codex():
    """Le pregunta la cuota a `codex app-server`, por su protocolo JSON-RPC (OpenAI lo marca como experimental)."""
    proceso = subprocess.Popen([programa("codex"), "app-server"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                               stderr=subprocess.DEVNULL, text=True, encoding="utf-8", start_new_session=True)
    reloj = threading.Timer(30, matar, [proceso])
    reloj.start()

    def enviar(mensaje):
        proceso.stdin.write(json.dumps(mensaje) + "\n")
        proceso.stdin.flush()

    try:
        enviar({"id": 1, "method": "initialize", "params": {"clientInfo": {"name": "equipo-ia", "version": "0.1.1"}}})
        for linea in proceso.stdout:
            mensaje = json.loads(linea)
            if mensaje.get("id") == 1:
                enviar({"method": "initialized"})
                enviar({"id": 2, "method": "account/rateLimits/read"})
            elif mensaje.get("id") == 2:
                limites = mensaje["result"]["rateLimits"]
                return [{"limite": duracion(v.get("windowDurationMins")), "usado": float(v["usedPercent"]),
                         "renueva": fecha(v.get("resetsAt"))}
                        for v in (limites.get("primary"), limites.get("secondary")) if v]
        raise ValueError("Codex cerró sin contestar")
    finally:
        reloj.cancel()
        matar(proceso)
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
    r = subprocess.run(["git", "-c", "core.fsmonitor=false", "-C", str(carpeta), *args], capture_output=True, timeout=120)
    return r.stdout if r.returncode == 0 else None


def foto(carpeta):
    """Estado del repo para comparar antes y después, o None si no es un repo con al menos un commit."""
    commit = git(carpeta, "rev-parse", "HEAD")
    if commit is None:
        return None
    raiz = Path(os.fsdecode(git(carpeta, "rev-parse", "--show-toplevel") or b".").rstrip("\n"))
    nuevos = {}
    for nombre in os.fsdecode(git(raiz, "ls-files", "--others", "--exclude-standard", "-z") or b"").split("\0"):
        ruta = raiz / nombre
        if nombre and ruta.is_file() and not ruta.is_symlink():
            nuevos[nombre] = hashlib.sha256(ruta.read_bytes()).digest()
    estado, diff = git(raiz, "status", "--porcelain", "-uall"), git(raiz, "diff", "--binary", "--no-ext-diff", "--no-textconv", "HEAD")
    if estado is None or diff is None:
        raise Salir(1, "No pude leer el estado de git.")
    return {"commit": commit, "estado": estado, "diff": diff, "nuevos": nuevos}


# ---------- agentes ----------

def lanzar(cmd, pedido, carpeta, a, log):
    """Corre el agente con el pedido por entrada estándar. La salida va al log a medida que sale."""
    errores = log.with_suffix(".err")
    with log.open("wb") as out, errores.open("wb") as err:
        # Grupo de procesos propio: si vence el plazo, se cierran también los procesos que haya abierto el agente.
        proceso = subprocess.Popen(cmd, cwd=carpeta, stdin=subprocess.PIPE, stdout=out, stderr=err,
                                   start_new_session=True)
        try:
            proceso.communicate(pedido.encode("utf-8"), timeout=a.timeout)
        except BaseException:
            matar(proceso)
            proceso.wait()
            raise
    return proceso.returncode, log.read_text("utf-8", "replace"), errores.read_text("utf-8", "replace").strip()


def correr_codex(pedido, carpeta, a, log):
    salida = log.with_suffix(".md")
    cmd = [programa("codex"), "exec", "--sandbox", "workspace-write" if a.modo == "hacer" else "read-only",
           "--skip-git-repo-check", "-C", str(carpeta), "-o", str(salida)]
    if a.modelo:
        cmd += ["-m", a.modelo]
    if a.esfuerzo:
        cmd += ["--effort", a.esfuerzo]
    rc, _, errores = lanzar([*cmd, "-"], pedido, carpeta, a, log)
    respuesta = salida.read_text("utf-8", "replace") if salida.exists() else ""
    return rc, respuesta, errores[-1500:] if rc or not respuesta.strip() else ""


def correr_gemini(pedido, carpeta, a, log):
    # Sin `-p`, agy toma el pedido de la entrada estándar: no hay límite de tamaño ni queda a la vista en `ps`.
    cmd = [programa("gemini"), "--output-format", "json", "--sandbox",
           "--mode", "accept-edits" if a.modo == "hacer" else "plan"]
    if a.modo == "hacer":
        # Corre comandos solo dentro del sandbox. Lo que quede afuera se niega.
        cmd += ["--settings", json.dumps({"toolPermission": "proceed-in-sandbox"})]
    if a.modelo:
        cmd += ["--model", a.modelo]
    if a.esfuerzo:
        cmd += ["--effort", a.esfuerzo]
    rc, texto, errores = lanzar(cmd, pedido, carpeta, a, log)
    try:
        datos = json.loads(texto)
    except ValueError:
        datos = {}
    if not isinstance(datos, dict):
        datos = {}
    respuesta = datos.get("response")
    completo = datos.get("status") == "SUCCESS" and isinstance(respuesta, str)
    # agy puede terminar con 0 aunque haya negado acciones: por eso los avisos se muestran siempre.
    negadas = datos.get("denied_actions")
    avisos = [None if completo else f"agy no terminó bien (estado: {datos.get('status')}).", datos.get("error"),
              negadas and f"Acciones negadas: {json.dumps(negadas, ensure_ascii=False)}", errores[-1500:]]
    return rc, respuesta if completo else "", "\n".join(str(t) for t in avisos if t)


def trabajar(a):
    cli = programa(a.agente)
    if not a.cd.is_dir():
        raise Salir(1, f"No existe la carpeta {a.cd}.")
    if not a.pedido.is_file():
        raise Salir(1, f"No existe el pedido {a.pedido}.")
    sesion = correr([cli, *LOGIN[a.agente]], timeout=60)
    if sesion.returncode != 0:
        detalle = (sesion.stderr or sesion.stdout).strip()[-300:]
        raise Salir(4, f"Falta iniciar sesión: la persona tiene que correr `{PROGRAMAS[a.agente]} login`. {detalle}")
    carpeta = a.cd.resolve()
    antes = foto(carpeta)
    if a.modo == "hacer" and (antes is None or antes["estado"]):
        raise Salir(5, "`hacer` necesita un repo git con al menos un commit y sin cambios pendientes.")
    agotados = [v for v in cuota(a.agente) or [] if v["usado"] >= a.tope]
    if agotados:
        raise Salir(3, f"Sin cuota en {a.agente}: {json.dumps(agotados, ensure_ascii=False)}")

    pedido = TRABAJO if a.modo == "hacer" else SOLO_LECTURA
    if a.modo == "revisar" and a.agente == "gemini":
        pedido += SIN_TERMINAL
    pedido += a.pedido.read_text("utf-8", "replace")
    log = Path(tempfile.mkdtemp(prefix=f"equipo-ia-{a.agente}-")) / f"{a.modo}.log"
    inicio = time.monotonic()
    try:
        rc_cli, respuesta, avisos = {"codex": correr_codex, "gemini": correr_gemini}[a.agente](pedido, carpeta, a, log)
        # Los otros códigos son diagnósticos del puente; un error del CLI siempre sale como 1.
        rc = 0 if rc_cli == 0 and respuesta.strip() else 1
    except subprocess.TimeoutExpired:
        rc, rc_cli, respuesta, avisos = 124, None, "", f"Se pasó de {a.timeout} segundos."
    try:
        cambio = None if antes is None else antes != foto(carpeta)
    except (Salir, OSError, subprocess.TimeoutExpired) as e:
        cambio, avisos = None, f"{avisos}\nNo pude comparar el repo: {e}".strip()
    print(json.dumps({"rc": rc, "rc_cli": rc_cli, "agente": a.agente, "modo": a.modo, "segundos": round(time.monotonic() - inicio, 1),
                      "cambio_el_repo": cambio,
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
        p.add_argument("--esfuerzo", help="low, medium, high…")
        p.add_argument("--tope", type=float, default=100, help="%% usado a partir del cual no arranca (100 = usar todo)")
        p.add_argument("--timeout", type=int, default=3600, help="segundos")
    a = ap.parse_args()
    # Si cancelan el puente, que también se cierre el agente.
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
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
