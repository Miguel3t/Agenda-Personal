import unittest

from agenda_personal.gastos import (
    MovimientoNoEncontrado,
    a_centimos,
    a_tipo_cambio,
    buscar_movimiento,
    calcular_montos,
    clasificar_gasto,
    convertir_a_soles,
    editar_gasto,
    excede_presupuesto,
    formato_dolares,
    formato_soles,
    formato_tipo_cambio,
    registrar_gasto,
    resumen_por_categoria,
)


class TestGastos(unittest.TestCase):
    def test_a_centimos(self):
        self.assertEqual(a_centimos("12.50"), 1250)

    def test_rechaza_monto_cero_o_invalido(self):
        for malo in ("0", "-5", "abc"):
            with self.assertRaises(ValueError):
                a_centimos(malo)

    def test_clasifica_por_nota(self):
        self.assertEqual(clasificar_gasto("Taxi al trabajo"), "transporte")
        self.assertEqual(clasificar_gasto("regalo"), "otros")

    def test_resumen_por_categoria_del_mes(self):
        gastos = [
            registrar_gasto(1, "10", "almuerzo", "2026-01-03"),
            registrar_gasto(2, "5.50", "cena", "2026-01-10"),
            registrar_gasto(3, "20", "taxi", "2026-02-01"),
        ]
        self.assertEqual(resumen_por_categoria(gastos, 2026, 1), {"comida": 1550})

    def test_presupuesto(self):
        g = [registrar_gasto(1, "100", "cine", "2026-01-03")]
        self.assertTrue(excede_presupuesto(g, 2026, 1, 5000))
        self.assertFalse(excede_presupuesto(g, 2026, 1, 20000))

    def test_formato_soles(self):
        self.assertEqual(formato_soles(1205), "S/ 12.05")

    def test_formato_soles_negativo(self):
        # Antes -1 se mostraba como "S/ -1.99"; ahora el saldo puede ser negativo.
        self.assertEqual(formato_soles(-1), "-S/ 0.01")
        self.assertEqual(formato_soles(-1750), "-S/ 17.50")


class TestMonedas(unittest.TestCase):
    def test_soles(self):
        self.assertEqual(calcular_montos("12.50"), (1250, None, None))
        self.assertEqual(calcular_montos("12.50", "pen", ""), (1250, None, None))

    def test_dolares(self):
        self.assertEqual(calcular_montos("100", "USD", "3.7512"), (37512, 10000, 37512))
        self.assertEqual(calcular_montos("10", "usd", 3.8), (3800, 1000, 38000))

    def test_redondeo_al_centimo(self):
        self.assertEqual(convertir_a_soles(1, 37500), 4)     # 0.0375 soles -> 4 céntimos (3.75)
        self.assertEqual(convertir_a_soles(1, 35000), 4)     # 3.5 céntimos -> 4 (mitad hacia arriba)
        self.assertEqual(convertir_a_soles(1, 34999), 3)

    def test_tipo_de_cambio(self):
        self.assertEqual(a_tipo_cambio("3.75"), 37500)
        self.assertEqual(a_tipo_cambio("3,7512"), 37512)
        for malo in ("0", "-3", "abc", "NaN", "3.75123", "21", "1e999999"):
            with self.assertRaises(ValueError, msg=malo):
                a_tipo_cambio(malo)
        self.assertEqual(formato_tipo_cambio(37500), "3.7500")
        self.assertEqual(formato_dolares(10005), "US$ 100.05")

    def test_errores(self):
        casos = [("10", "USD", None), ("10", "PEN", "3.7"), ("10", "EUR", None),
                 ("0.01", "USD", "0.0001"), ("90000", "USD", "3.8")]
        for monto, moneda, tc in casos:
            with self.assertRaises(ValueError, msg=(monto, moneda, tc)):
                calcular_montos(monto, moneda, tc)


class TestRegistrarYEditarGasto(unittest.TestCase):
    def test_categoria_manual_o_automatica(self):
        self.assertEqual(registrar_gasto(1, "5", "taxi").categoria, "transporte")
        self.assertEqual(registrar_gasto(1, "5", "taxi", categoria="ocio").categoria, "ocio")
        with self.assertRaises(ValueError):
            registrar_gasto(1, "5", "taxi", categoria="viajes")

    def test_editar_mantiene_el_id(self):
        g = registrar_gasto(7, "5", "taxi", "2026-01-03")
        editar_gasto(g, "10", "Curso", "2026-01-04", "USD", "3.5")
        self.assertEqual((g.id, g.monto_centimos, g.moneda, g.monto_original_centimos, g.tipo_cambio, g.fecha),
                         (7, 3500, "USD", 1000, 35000, "2026-01-04"))

    def test_editar_invalido_no_cambia_nada(self):
        g = registrar_gasto(7, "5", "taxi", "2026-01-03")
        with self.assertRaises(ValueError):
            editar_gasto(g, "10", "taxi", "2026-01-04", "USD", None)
        self.assertEqual((g.monto_centimos, g.moneda, g.fecha), (500, "PEN", "2026-01-03"))

    def test_buscar_movimiento(self):
        gastos = [registrar_gasto(1, "5", "a"), registrar_gasto(2, "6", "b")]
        self.assertIs(buscar_movimiento(gastos, 2), gastos[1])
        with self.assertRaises(MovimientoNoEncontrado) as ctx:
            buscar_movimiento(gastos, 9, "ingreso")
        self.assertIn("ingreso #9", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
