import unittest

from agenda_personal.eventos import (
    MAX_INVITADOS,
    EventoNoEncontrado,
    buscar_evento,
    cancelar_evento,
    crear_evento,
    editar_evento,
    es_fecha_hora,
    reactivar_evento,
    validar_fecha_hora,
    validar_invitados,
)


def _evento(**cambios):
    datos = {"titulo": "Reunión de equipo", "inicio": "2026-12-20T10:00", "fin": "2026-12-20T11:00"}
    datos.update(cambios)
    return crear_evento(1, **datos)


class TestCrearEvento(unittest.TestCase):
    def test_crear(self):
        e = _evento(lugar=" Sala\r\n2 ", descripcion="Revisar\x1b[31m avances",
                    invitados=["Ana@Ejemplo.com", "ana@ejemplo.com", " luis@ejemplo.pe ", ""])
        self.assertEqual((e.titulo, e.lugar, e.descripcion, e.estado), ("Reunión de equipo", "Sala 2",
                                                                         "Revisar [31m avances", "confirmado"))
        self.assertEqual(e.invitados, ["ana@ejemplo.com", "luis@ejemplo.pe"])

    def test_normaliza_fecha_hora(self):
        e = _evento(inicio="2026-12-20 10:00:59", fin="2026-12-20T11:30")
        self.assertEqual((e.inicio, e.fin), ("2026-12-20T10:00", "2026-12-20T11:30"))

    def test_datos_invalidos(self):
        casos = {
            "título vacío": {"titulo": "  "},
            "sin inicio": {"inicio": None},
            "inicio no ISO": {"inicio": "20/12/2026 10:00"},
            "fin antes del inicio": {"fin": "2026-12-20T09:00"},
            "fin igual al inicio": {"fin": "2026-12-20T10:00"},
            "con zona horaria": {"inicio": "2026-12-20T10:00+05:00"},
            "correo no válido": {"invitados": ["sin-arroba"]},
            "invitados no lista": {"invitados": "ana@ejemplo.com"},
            "invitado numérico": {"invitados": [5]},
        }
        for nombre, cambio in casos.items():
            with self.assertRaises(ValueError, msg=nombre):
                _evento(**cambio)

    def test_maximo_de_invitados(self):
        self.assertEqual(len(validar_invitados([f"p{i}@ejemplo.com" for i in range(MAX_INVITADOS)])), MAX_INVITADOS)
        with self.assertRaises(ValueError):
            validar_invitados([f"p{i}@ejemplo.com" for i in range(MAX_INVITADOS + 1)])

    def test_formato_fecha_hora(self):
        self.assertTrue(es_fecha_hora("2026-12-20T10:00"))
        for malo in ("2026-12-20T10:00:00", "2026-12-20", "2026-13-20T10:00", 20261220, None):
            self.assertFalse(es_fecha_hora(malo), malo)
        self.assertEqual(validar_fecha_hora("2026-12-20", "inicio"), "2026-12-20T00:00")


class TestEditarYEstado(unittest.TestCase):
    def test_editar_detalles_e_invitados(self):
        e = _evento(invitados=["ana@ejemplo.com"])
        cancelar_evento(e)
        editar_evento(e, "Reunión movida", "2026-12-21T15:00", "2026-12-21T16:00", "Zoom", "",
                      ["luis@ejemplo.pe"])
        self.assertEqual((e.id, e.titulo, e.inicio, e.lugar, e.invitados), (1, "Reunión movida", "2026-12-21T15:00",
                                                                            "Zoom", ["luis@ejemplo.pe"]))
        self.assertEqual(e.estado, "cancelado")  # editar no cambia el estado

    def test_editar_invalido_no_cambia_nada(self):
        e = _evento(invitados=["ana@ejemplo.com"])
        with self.assertRaises(ValueError):
            editar_evento(e, "Otro", "2026-12-21T15:00", "2026-12-21T14:00", invitados=[])
        self.assertEqual((e.titulo, e.inicio, e.invitados), ("Reunión de equipo", "2026-12-20T10:00", ["ana@ejemplo.com"]))

    def test_cancelar_y_reactivar(self):
        e = _evento()
        self.assertEqual(cancelar_evento(e).estado, "cancelado")
        with self.assertRaises(ValueError):
            cancelar_evento(e)
        self.assertEqual(reactivar_evento(e).estado, "confirmado")
        with self.assertRaises(ValueError):
            reactivar_evento(e)

    def test_buscar(self):
        eventos = [_evento()]
        self.assertIs(buscar_evento(eventos, 1), eventos[0])
        with self.assertRaises(EventoNoEncontrado):
            buscar_evento(eventos, 2)


if __name__ == "__main__":
    unittest.main()
