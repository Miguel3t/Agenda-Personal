"""Pruebas del subcomando `ingreso` de la línea de comandos."""
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from agenda_personal import cli


def ejecutar(*argumentos):
    salida, errores = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(salida), contextlib.redirect_stderr(errores):
        codigo = cli.main(list(argumentos))
    return codigo, salida.getvalue(), errores.getvalue()


class TestIngresoCli(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        carpeta = Path(self.tmp.name)
        self.base = ["--datos", str(carpeta / "tareas.json"), "--gastos", str(carpeta / "gastos.json")]
        self.ruta = carpeta / "ingresos.json"

    def test_registra_en_centimos_junto_a_gastos(self):
        codigo, salida, _ = ejecutar(*self.base, "ingreso", "1500.50", "pago de proyecto")
        self.assertEqual(codigo, 0)
        self.assertEqual(salida.strip(), "Ingreso #1: S/ 1500.50 (otros)")
        datos = json.loads(self.ruta.read_text(encoding="utf-8"))
        self.assertEqual(datos[0]["monto_centimos"], 150050)
        self.assertEqual(datos[0]["categoria"], "otros")
        self.assertEqual(datos[0]["nota"], "pago de proyecto")

    def test_categoria_elegida_e_ids_consecutivos(self):
        ejecutar(*self.base, "ingreso", "10", "a")
        codigo, salida, _ = ejecutar(*self.base, "ingreso", "20", "b", "--categoria", "sueldo")
        self.assertEqual(codigo, 0)
        self.assertIn("Ingreso #2", salida)
        self.assertIn("(sueldo)", salida)

    def test_monto_invalido_no_guarda_nada(self):
        for malo in ("0", "-5", "abc", "1.234"):
            codigo, _, errores = ejecutar(*self.base, "ingreso", malo, "x")
            self.assertEqual(codigo, 1, malo)
            self.assertTrue(errores.startswith("Error:"), malo)
        self.assertFalse(self.ruta.exists())

    def test_categoria_desconocida_se_rechaza(self):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            cli.main([*self.base, "ingreso", "10", "x", "--categoria", "premio"])
        self.assertFalse(self.ruta.exists())


if __name__ == "__main__":
    unittest.main()
