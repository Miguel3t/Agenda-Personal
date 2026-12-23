import unittest
from datetime import date, timedelta

from agenda_personal.gastos import resumen_por_categoria
from agenda_personal.ingresos import CATEGORIAS_INGRESO, editar_ingreso, registrar_ingreso


class TestIngresos(unittest.TestCase):
    def test_registrar_en_soles(self):
        i = registrar_ingreso(1, "3500", "sueldo", "  Sueldo\r\nde enero ", "2026-01-30")
        self.assertEqual((i.monto_centimos, i.categoria, i.nota, i.fecha, i.moneda), (350000, "sueldo",
                                                                                     "Sueldo de enero", "2026-01-30", "PEN"))

    def test_registrar_en_dolares(self):
        i = registrar_ingreso(1, "1000", "honorarios", "Proyecto", "2026-01-30", "USD", "3.75")
        self.assertEqual((i.monto_centimos, i.monto_original_centimos, i.tipo_cambio), (375000, 100000, 37500))

    def test_categoria_obligatoria_y_valida(self):
        self.assertEqual(CATEGORIAS_INGRESO, ("sueldo", "honorarios", "ventas", "otros"))
        for categoria in (None, "", "herencia", "comida"):
            with self.assertRaises(ValueError, msg=categoria):
                registrar_ingreso(1, "10", categoria, "")

    def test_fecha_por_defecto_y_no_futura(self):
        self.assertEqual(registrar_ingreso(1, "10", "otros", "").fecha, date.today().isoformat())
        with self.assertRaises(ValueError):
            registrar_ingreso(1, "10", "otros", "", (date.today() + timedelta(days=1)).isoformat())

    def test_editar(self):
        i = registrar_ingreso(4, "10", "ventas", "a", "2026-01-02")
        editar_ingreso(i, "20", "otros", "b", "2026-01-03")
        self.assertEqual((i.id, i.monto_centimos, i.categoria, i.nota, i.fecha), (4, 2000, "otros", "b", "2026-01-03"))
        with self.assertRaises(ValueError):
            editar_ingreso(i, "0", "otros", "b")
        self.assertEqual(i.monto_centimos, 2000)

    def test_resumen_reutiliza_el_de_gastos(self):
        ingresos = [registrar_ingreso(1, "10", "ventas", "", "2026-01-02"),
                    registrar_ingreso(2, "5", "ventas", "", "2026-01-20"),
                    registrar_ingreso(3, "7", "sueldo", "", "2026-02-01")]
        self.assertEqual(resumen_por_categoria(ingresos, 2026, 1), {"ventas": 1500})


if __name__ == "__main__":
    unittest.main()
