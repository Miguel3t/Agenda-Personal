import tempfile
import unittest
from pathlib import Path

from agenda_personal import storage
from agenda_personal.gastos import Gasto
from agenda_personal.tareas import Tarea


class TestStorage(unittest.TestCase):
    def test_guardar_y_cargar_tareas(self):
        with tempfile.TemporaryDirectory() as d:
            ruta = Path(d) / "t.json"
            storage.guardar([Tarea(1, "Pagar la luz", "febrero", "personal")], ruta)
            self.assertEqual(storage.cargar(ruta)[0].titulo, "Pagar la luz")

    def test_cargar_inexistente_devuelve_lista_vacia(self):
        self.assertEqual(storage.cargar("no_existe.json"), [])

    def test_siguiente_id(self):
        self.assertEqual(storage.siguiente_id([Tarea(7, "a", "b", "c")]), 8)

    def test_guardar_y_cargar_gastos(self):
        with tempfile.TemporaryDirectory() as d:
            ruta = Path(d) / "g.json"
            storage.guardar_gastos([Gasto(1, 1250, "comida", "almuerzo", "2026-01-03")], ruta)
            self.assertEqual(storage.cargar_gastos(ruta)[0].monto_centimos, 1250)


if __name__ == "__main__":
    unittest.main()
