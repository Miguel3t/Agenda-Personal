"""Pruebas de los hooks pruebas_rapidas.py (PostToolUse) y contexto_agenda.py (SessionStart)."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
PRUEBAS_RAPIDAS = RAIZ / ".claude" / "hooks" / "pruebas_rapidas.py"
CONTEXTO = RAIZ / ".claude" / "hooks" / "contexto_agenda.py"


def ejecutar(hook, proyecto, entrada=""):
    entorno = {**os.environ, "CLAUDE_PROJECT_DIR": str(proyecto)}
    return subprocess.run([sys.executable, str(hook)], input=entrada, capture_output=True, text=True,
                          encoding="utf-8", timeout=60, env=entorno)


def evento(ruta):
    return json.dumps({"hook_event_name": "PostToolUse", "tool_name": "Edit", "tool_input": {"file_path": ruta}})


class TestPruebasRapidas(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.proyecto = Path(self._tmp.name)
        (self.proyecto / "tests").mkdir()

    def prueba(self, cuerpo):
        (self.proyecto / "tests" / "test_x.py").write_text(
            "import unittest\n\nclass T(unittest.TestCase):\n    def test_a(self):\n        " + cuerpo + "\n",
            encoding="utf-8")

    def test_no_py_no_hace_nada(self):
        self.prueba("self.fail('no debía ejecutarse')")
        r = ejecutar(PRUEBAS_RAPIDAS, self.proyecto, evento("README.md"))
        self.assertEqual((r.returncode, r.stderr), (0, ""))

    def test_py_con_pruebas_en_verde(self):
        self.prueba("self.assertTrue(True)")
        r = ejecutar(PRUEBAS_RAPIDAS, self.proyecto, evento("agenda_personal/cli.py"))
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_py_con_pruebas_en_rojo_sale_con_2(self):
        self.prueba("self.assertEqual(1, 2, 'fallo sembrado')")
        r = ejecutar(PRUEBAS_RAPIDAS, self.proyecto, evento("C:\\proyecto\\agenda_personal\\WEB.PY"))
        self.assertEqual(r.returncode, 2)
        self.assertIn("WEB.PY", r.stderr)
        self.assertIn("fallo sembrado", r.stderr)
        self.assertIn("FAILED", r.stderr)

    def test_resumen_del_error_en_utf8(self):
        self.prueba("self.assertEqual(1, 2, 'falló la conversión')")
        entorno = {**os.environ, "CLAUDE_PROJECT_DIR": str(self.proyecto), "PYTHONIOENCODING": "cp1252", "PYTHONUTF8": "0"}
        r = subprocess.run([sys.executable, str(PRUEBAS_RAPIDAS)], input=evento("a.py").encode("utf-8"),
                           capture_output=True, timeout=60, env=entorno)
        self.assertEqual(r.returncode, 2)
        self.assertIn("falló la conversión".encode("utf-8"), r.stderr)
        self.assertIn("Corrígelo".encode("utf-8"), r.stderr)

    def test_json_invalido_no_bloquea(self):
        r = ejecutar(PRUEBAS_RAPIDAS, self.proyecto, "no es json")
        self.assertEqual(r.returncode, 1)


class TestContextoAgenda(unittest.TestCase):
    def test_imprime_el_resumen(self):
        r = ejecutar(CONTEXTO, RAIZ)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("Tareas pendientes:", r.stdout)

    def test_salida_en_utf8_aunque_la_consola_no_lo_sea(self):
        # Claude Code lee la salida como UTF-8; en Windows la consola suele ser cp1252.
        entorno = {**os.environ, "CLAUDE_PROJECT_DIR": str(RAIZ), "PYTHONIOENCODING": "cp1252", "PYTHONUTF8": "0"}
        r = subprocess.run([sys.executable, str(CONTEXTO)], capture_output=True, timeout=60, env=entorno)
        self.assertIn("sesión".encode("utf-8"), r.stdout)

    def test_si_falla_no_bloquea(self):
        with tempfile.TemporaryDirectory() as vacia:  # sin el paquete agenda_personal
            r = ejecutar(CONTEXTO, vacia)
        self.assertEqual(r.returncode, 0)
        self.assertEqual(r.stdout, "")
        self.assertIn("contexto_agenda", r.stderr)


if __name__ == "__main__":
    unittest.main()
