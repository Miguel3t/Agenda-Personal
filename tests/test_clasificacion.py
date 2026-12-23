import json
import unittest
from pathlib import Path

from agenda_personal.clasificacion import exactitud, validar_estructura

RAIZ = Path(__file__).resolve().parent.parent


def _cargar(ruta: str):
    return json.loads((RAIZ / ruta).read_text(encoding="utf-8"))


class TestClasificacion(unittest.TestCase):
    def test_ejemplo_es_valido_y_exacto(self):
        salida = _cargar("docs/ejemplo_clasificacion_salida.json")
        self.assertEqual(validar_estructura(salida), [])
        r = exactitud(salida, _cargar("data/clasificacion_esperada.json"))
        self.assertEqual((r["exactitud_categoria"], r["exactitud_prioridad"]), (1.0, 1.0))

    def test_detecta_categoria_invalida(self):
        salida = {"tareas": [{"id": 1, "categoria": "magia", "prioridad": "alta",
                               "motivo": "x", "requiere_atencion": False}]}
        self.assertTrue(validar_estructura(salida))

    def test_detecta_campos_faltantes(self):
        self.assertTrue(validar_estructura({"tareas": [{"id": 1}]}))

    def test_exactitud_parcial(self):
        salida = _cargar("docs/ejemplo_clasificacion_salida.json")
        salida["tareas"][0]["categoria"] = "otros"
        r = exactitud(salida, _cargar("data/clasificacion_esperada.json"))
        self.assertAlmostEqual(r["exactitud_categoria"], 11 / 12)


if __name__ == "__main__":
    unittest.main()
