"""Pruebas del puente con versiones simuladas de `codex` y `agy`: no gastan cuota ni necesitan cuenta."""
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

PUENTE = Path(__file__).parents[1] / "plugins/equipo-ia/skills/equipo-ia/scripts/puente.py"

CODEX = r'''
import json, os, sys, time
a = sys.argv[1:]
if a[:2] == ["login", "status"]: sys.exit(int(os.environ.get("SIN_SESION", "0")))
if a == ["app-server"]:
    if os.environ.get("CUOTA_ROTA"): sys.exit(1)
    for linea in sys.stdin:
        m = json.loads(linea)
        if m.get("id") == 1: print(json.dumps({"id": 1, "result": {}}), flush=True)
        if m.get("id") == 2:
            v = lambda u, d: {"usedPercent": u, "windowDurationMins": d, "resetsAt": 1800000000}
            print(json.dumps({"id": 2, "result": {"rateLimits": {
                "primary": v(0, 300), "secondary": v(float(os.environ.get("USADO", "10")), 10080)}}}), flush=True)
    sys.exit()
pedido = sys.stdin.read()
if os.environ.get("LENTO"):
    import subprocess
    subprocess.Popen([sys.executable, "-c", f"import time; time.sleep(3); open({os.environ['LENTO']!r}, 'w')"])
    print("salida parcial", flush=True)
    time.sleep(10)
if os.environ.get("RC"): sys.exit(int(os.environ["RC"]))
if os.environ.get("ESCRIBE"): open(os.environ["ESCRIBE"], "a").write("cambio\n")
if not os.environ.get("MUDO"):
    open(a[a.index("-o") + 1], "w").write("ARGS " + " ".join(a) + "\nPEDIDO " + pedido)
'''
AGY = r'''
import json, os, sys
a = sys.argv[1:]
if a == ["login", "--status"]: sys.exit(int(os.environ.get("SIN_SESION", "0")))
if a[0] == "usage":
    libre = 1 - float(os.environ.get("USADO", "10")) / 100
    print(json.dumps({"command": {"data": {"groups": [{"name": "Gemini", "buckets": [
        {"name": "x", "window": "weekly", "remaining_fraction": libre, "reset_time": "2030-01-01"}]}]}}})); sys.exit()
if os.environ.get("ESCRIBE"): open(os.environ["ESCRIBE"], "a").write("cambio\n")
pedido = sys.stdin.read()
print(json.dumps({"status": "SUCCESS", "denied_actions": [{"action": "command"}] if os.environ.get("NEGADA") else None,
                  "response": "" if os.environ.get("MUDO") else "ARGS " + " ".join(a) + "\nPEDIDO " + pedido}))
'''


class Puente(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.base = Path(t.name)
        self.bin, self.repo = self.base / "bin", self.base / "repo"
        self.bin.mkdir()
        self.repo.mkdir()
        for nombre, codigo in (("codex", CODEX), ("agy", AGY)):
            f = self.bin / nombre
            f.write_text(f"#!{sys.executable}\n{codigo}")
            f.chmod(0o755)
        self.pedido = self.base / "pedido.md"
        self.pedido.write_text("mi encargo")
        (self.repo / "a.txt").write_text("hola\n")
        for args in (["init", "-q"], ["add", "."],
                     ["-c", "user.name=x", "-c", "user.email=x@x", "-c", "commit.gpgsign=false", "commit", "-qm", "x"]):
            subprocess.run(["git", "-C", str(self.repo), *args], check=True)

    def correr(self, *args, **entorno):
        if args[0] != "cuota":
            args = (*args[:2], "--pedido", str(self.pedido), "--cd", str(self.repo), *args[2:])
        env = {**os.environ, "PATH": f"{self.bin}:/usr/bin:/bin", "TMPDIR": str(self.base), **entorno}
        r = subprocess.run([sys.executable, str(PUENTE), *args], capture_output=True, text=True, env=env)
        datos = json.loads(r.stdout.splitlines()[0]) if r.stdout.startswith("{") else {}
        return r, datos

    def test_cuota_de_los_dos(self):
        r, _ = self.correr("cuota")
        codex, gemini = map(json.loads, r.stdout.splitlines())
        self.assertEqual([v["limite"] for v in codex["limites"]], ["5 horas", "semanal"])
        self.assertEqual(gemini["limites"][0]["usado"], 10.0)

    def test_revisar_usa_modos_de_solo_lectura(self):
        for agente, esperado in (("codex", "--sandbox read-only"), ("gemini", "--sandbox --mode plan")):
            with self.subTest(agente):
                r, datos = self.correr("revisar", agente)
                self.assertEqual((r.returncode, datos["cambio_el_repo"]), (0, False), r.stderr)
                self.assertIn(esperado, r.stdout)
                self.assertIn("mi encargo", r.stdout)

    def test_revisar_avisa_si_algo_escribio(self):
        for archivo in ("a.txt", "nuevo.txt"):
            with self.subTest(archivo):
                _, datos = self.correr("revisar", "gemini", ESCRIBE=str(self.repo / archivo))
                self.assertTrue(datos["cambio_el_repo"])

    def test_detecta_cambios_en_un_archivo_sin_seguimiento(self):
        (self.repo / "nuevo.txt").write_text("previo\n")
        _, datos = self.correr("revisar", "codex", ESCRIBE=str(self.repo / "nuevo.txt"))
        self.assertTrue(datos["cambio_el_repo"])

    def test_hacer_escribe_con_sandbox(self):
        for agente, esperado in (("codex", "--sandbox workspace-write"), ("gemini", "--sandbox --mode accept-edits")):
            with self.subTest(agente):
                r, datos = self.correr("hacer", agente, ESCRIBE=str(self.repo / "a.txt"))
                self.assertEqual((r.returncode, datos["cambio_el_repo"]), (0, True), r.stderr)
                self.assertIn(esperado, r.stdout)
                subprocess.run(["git", "-C", str(self.repo), "checkout", "-q", "."], check=True)

    def test_hacer_exige_repo_limpio(self):
        (self.repo / "a.txt").write_text("sin commit\n")
        for agente in ("codex", "gemini"):
            self.assertEqual(self.correr("hacer", agente)[0].returncode, 5)

    def test_sin_cuota_y_tope(self):
        for agente in ("codex", "gemini"):
            with self.subTest(agente):
                self.assertEqual(self.correr("revisar", agente, USADO="100")[0].returncode, 3)
                self.assertEqual(self.correr("revisar", agente, USADO="95")[0].returncode, 0)
                self.assertEqual(self.correr("revisar", agente, "--tope", "70", USADO="95")[0].returncode, 3)

    def test_cuota_desconocida_no_frena(self):
        self.assertEqual(self.correr("revisar", "codex", CUOTA_ROTA="1")[0].returncode, 0)

    def test_sin_sesion(self):
        for agente in ("codex", "gemini"):
            self.assertEqual(self.correr("revisar", agente, SIN_SESION="1")[0].returncode, 4)

    def test_sin_instalar(self):
        (self.bin / "agy").unlink()
        self.assertEqual(self.correr("revisar", "gemini")[0].returncode, 127)
        self.assertIn("No encontré", self.correr("cuota")[0].stdout)

    def test_respuesta_vacia_es_error(self):
        for agente in ("codex", "gemini"):
            self.assertEqual(self.correr("revisar", agente, MUDO="1")[0].returncode, 1)

    def test_muestra_avisos_de_gemini(self):
        _, datos = self.correr("revisar", "gemini", NEGADA="1")
        self.assertIn("Acciones negadas", datos["avisos"])

    def test_timeout(self):
        tarde = self.repo / "tarde.txt"
        r, datos = self.correr("revisar", "codex", "--timeout", "2", LENTO=str(tarde))
        self.assertEqual(r.returncode, 124)
        self.assertIn("salida parcial", Path(datos["log"]).read_text())
        time.sleep(4)
        self.assertFalse(tarde.exists(), "un proceso hijo siguió escribiendo después del plazo")

    def test_cancelar_el_puente_cierra_al_agente(self):
        tarde = self.repo / "tarde.txt"
        env = {**os.environ, "PATH": f"{self.bin}:/usr/bin:/bin", "TMPDIR": str(self.base), "LENTO": str(tarde)}
        p = subprocess.Popen([sys.executable, str(PUENTE), "revisar", "codex", "--pedido", str(self.pedido),
                              "--cd", str(self.repo)], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        logs = lambda: [f for f in self.base.glob("equipo-ia-*/revisar.log") if f.read_text()]
        limite = time.time() + 15
        while not logs() and time.time() < limite:
            time.sleep(0.05)
        p.terminate()
        self.assertEqual(p.wait(10), 143)
        time.sleep(4)
        self.assertFalse(tarde.exists(), "el agente siguió escribiendo después de cancelar")

    def test_error_del_cli_no_se_confunde_con_falta_de_cuota(self):
        r, datos = self.correr("revisar", "codex", RC="3")
        self.assertEqual((r.returncode, datos["rc_cli"]), (1, 3))

    def test_pedido_grande(self):
        self.pedido.write_text("x" * 3_000_000)
        for agente in ("codex", "gemini"):
            self.assertEqual(self.correr("revisar", agente)[0].returncode, 0)

    def test_detecta_cambios_en_un_binario_ya_modificado(self):
        imagen = self.repo / "b.bin"
        imagen.write_bytes(b"\0" * 50)
        subprocess.run(["git", "-C", str(self.repo), "add", "."], check=True)
        subprocess.run(["git", "-C", str(self.repo), "-c", "user.name=x", "-c", "user.email=x@x",
                        "-c", "commit.gpgsign=false", "commit", "-qm", "b"], check=True)
        imagen.write_bytes(b"\0" * 60)
        _, datos = self.correr("revisar", "codex", ESCRIBE=str(imagen))
        self.assertTrue(datos["cambio_el_repo"])


if __name__ == "__main__":
    unittest.main()
