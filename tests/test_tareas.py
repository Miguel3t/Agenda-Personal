import unittest
from datetime import datetime, timedelta

from agenda_personal.tareas import (
    Tarea,
    TareaNoEncontrada,
    calcular_prioridad,
    clasificar,
    completar_tarea,
    crear_tarea,
    editar_tarea,
    validar_padre,
    vencida,
)


def _tarea(horas_atras: float, prioridad: str = "alta", estado: str = "pendiente") -> Tarea:
    creado = (datetime.now() - timedelta(hours=horas_atras)).isoformat(timespec="seconds")
    return Tarea(1, "t", "d", "personal", "trabajo", prioridad, estado, creado)


class TestClasificar(unittest.TestCase):
    def test_clasifica_en_minusculas(self):
        self.assertEqual(clasificar("preparar el informe del cliente"), "trabajo")

    def test_clasifica_ignorando_mayusculas(self):
        self.assertEqual(clasificar("Pagar la FACTURA de luz"), "finanzas")

    def test_sin_coincidencia_es_otros(self):
        self.assertEqual(clasificar("llamar a un amigo"), "otros")


class TestPrioridad(unittest.TestCase):
    def test_urgente_es_critica(self):
        self.assertEqual(calcular_prioridad("estudio", "Urgente: examen mañana"), "critica")

    def test_finanzas_es_alta(self):
        self.assertEqual(calcular_prioridad("finanzas", "pagar la tarjeta"), "alta")


class TestCrearTarea(unittest.TestCase):
    def test_crea_tarea_clasificada(self):
        t = crear_tarea(1, "Enviar informe", "informe mensual para el cliente", "personal")
        self.assertEqual((t.categoria, t.prioridad), ("trabajo", "alta"))

    def test_rechaza_titulo_vacio(self):
        with self.assertRaises(ValueError):
            crear_tarea(1, "   ", "descripción", "personal")


class TestVencida(unittest.TestCase):
    def test_vencida_tras_dos_dias(self):
        self.assertTrue(vencida(_tarea(horas_atras=49)))

    def test_no_vencida_si_es_reciente(self):
        self.assertFalse(vencida(_tarea(horas_atras=1)))

    def test_hecha_no_vence(self):
        self.assertFalse(vencida(_tarea(horas_atras=49, estado="hecha")))

    def test_vence_con_fecha_limite_pasada(self):
        t = _tarea(horas_atras=1)
        t.fecha_limite = "2000-01-01"
        self.assertTrue(vencida(t))


class TestCompletarTarea(unittest.TestCase):
    def test_marca_hecha_solo_la_tarea_pedida(self):
        tareas = [_tarea(0), Tarea(2, "otra", "d", "personal")]
        t = completar_tarea(tareas, 2)
        self.assertIs(t, tareas[1])
        self.assertEqual([x.estado for x in tareas], ["pendiente", "hecha"])

    def test_id_inexistente(self):
        with self.assertRaises(TareaNoEncontrada) as ctx:
            completar_tarea([_tarea(0)], 99)
        self.assertIsInstance(ctx.exception, ValueError)
        self.assertIn("#99", str(ctx.exception))

    def test_principal_con_subtareas_pendientes(self):
        tareas = [Tarea(1, "Mudanza", "", "p"), Tarea(2, "Embalar", "", "p", padre_id=1)]
        with self.assertRaises(ValueError) as ctx:
            completar_tarea(tareas, 1)
        self.assertIn("#2", str(ctx.exception))
        self.assertEqual(tareas[0].estado, "pendiente")
        completar_tarea(tareas, 2)
        self.assertEqual(completar_tarea(tareas, 1).estado, "hecha")


class TestEditarTarea(unittest.TestCase):
    def test_recalcula_y_limpia(self):
        t = crear_tarea(1, "Comprar pan", "", "personal", "2026-02-10")
        editar_tarea(t, "  Pagar\x1b[31m la factura ", "hoy mismo", None)
        self.assertEqual((t.titulo, t.descripcion, t.fecha_limite), ("Pagar [31m la factura", "hoy mismo", None))
        self.assertEqual((t.categoria, t.prioridad), ("finanzas", "critica"))

    def test_datos_invalidos_no_cambian_nada(self):
        t = crear_tarea(1, "Comprar pan", "", "personal", "2026-02-10")
        for titulo, fecha in (("", None), ("X", "10/02/2026")):
            with self.assertRaises(ValueError):
                editar_tarea(t, titulo, "", fecha)
        self.assertEqual((t.titulo, t.fecha_limite), ("Comprar pan", "2026-02-10"))


class TestValidarPadre(unittest.TestCase):
    def setUp(self):
        self.tareas = [Tarea(1, "Mudanza", "", "p"), Tarea(2, "Embalar", "", "p", padre_id=1)]

    def test_validos(self):
        self.assertIsNone(validar_padre(self.tareas, None))
        self.assertEqual(validar_padre(self.tareas, 1), 1)

    def test_invalidos(self):
        for padre in (99, 2, "1", True, 1.0):
            with self.assertRaises(ValueError, msg=repr(padre)):
                validar_padre(self.tareas, padre)


if __name__ == "__main__":
    unittest.main()
