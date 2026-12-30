"""Pruebas del script de la skill /sincronizar-agenda."""
import importlib.util
import tempfile
import unittest
from dataclasses import asdict
from datetime import timedelta, timezone
from pathlib import Path

from agenda_personal import storage
from agenda_personal.eventos import cancelar_evento, crear_evento

RUTA = Path(__file__).resolve().parent.parent / ".claude" / "skills" / "sincronizar-agenda" / "eventos_agenda.py"
_spec = importlib.util.spec_from_file_location("eventos_agenda", RUTA)
sinc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sinc)

LIMA = timezone(timedelta(hours=-5))


def google(titulo="Clase", inicio="2027-01-01T00:30:00Z", fin="2027-01-01T01:30:00Z", **extra):
    return {"summary": titulo, "start": {"dateTime": inicio}, "end": {"dateTime": fin}, **extra}


def local(titulo="Clase", inicio="2026-12-31T19:30", fin="2026-12-31T20:30", evento_id=1):
    return crear_evento(evento_id, titulo, inicio, fin)


def comparar(eventos_google, eventos_agenda):
    return sinc.comparar(eventos_google, [asdict(e) for e in eventos_agenda], "2026-12-29", "2027-01-05", LIMA)


class TestComparar(unittest.TestCase):
    def test_utc_se_convierte_a_hora_local(self):
        plan = comparar([google()], [])
        self.assertEqual(plan["crear_en_agenda"],
                         [{"titulo": "Clase", "inicio": "2026-12-31T19:30", "fin": "2026-12-31T20:30", "lugar": ""}])

    def test_mismo_evento_no_se_duplica(self):
        plan = comparar([google(titulo=" clase ")], [local()])
        self.assertEqual(len(plan["iguales"]), 1)
        self.assertEqual(plan["crear_en_agenda"] + plan["crear_en_google"] + plan["diferencias"], [])

    def test_solo_en_la_agenda_va_a_google(self):
        plan = comparar([], [local()])
        self.assertEqual([e["id"] for e in plan["crear_en_google"]], [1])

    def test_otra_hora_es_diferencia(self):
        plan = comparar([google()], [local(inicio="2026-12-31T18:00")])
        self.assertEqual(len(plan["diferencias"]), 1)
        self.assertEqual(plan["crear_en_agenda"] + plan["crear_en_google"], [])

    def test_cancelado_en_la_agenda(self):
        cancelado = cancelar_evento(local())
        self.assertEqual(len(comparar([google()], [cancelado])["diferencias"]), 1)
        self.assertEqual(comparar([], [cancelado])["crear_en_google"], [])

    def test_todo_el_dia_se_omite_con_motivo(self):
        plan = comparar([{"summary": "Feriado", "start": {"date": "2027-01-01"}, "end": {"date": "2027-01-02"}}], [])
        self.assertEqual(plan["crear_en_agenda"], [])
        self.assertIn("todo el día", plan["omitidos"][0]["motivo"])

    def test_fuera_del_periodo_se_ignora(self):
        plan = comparar([google(inicio="2027-02-01T15:00:00Z", fin="2027-02-01T16:00:00Z")],
                        [local(inicio="2026-01-01T10:00", fin="2026-01-01T11:00")])
        self.assertFalse(any(plan.values()))


class TestImportar(unittest.TestCase):
    def setUp(self):
        carpeta = tempfile.TemporaryDirectory()
        self.addCleanup(carpeta.cleanup)
        self.ruta = Path(carpeta.name) / "eventos.json"
        self.nuevo = {"titulo": "Clase", "inicio": "2026-12-31T19:30", "fin": "2026-12-31T20:30", "lugar": ""}

    def test_importar_dos_veces_no_duplica(self):
        self.assertEqual(len(sinc.importar([self.nuevo], self.ruta)), 1)
        self.assertEqual(sinc.importar([self.nuevo], self.ruta), [])
        self.assertEqual([e.titulo for e in storage.cargar_eventos(self.ruta)], ["Clase"])

    def test_un_evento_invalido_no_guarda_ninguno(self):
        with self.assertRaises(ValueError):
            sinc.importar([self.nuevo, {**self.nuevo, "titulo": ""}], self.ruta)
        self.assertFalse(self.ruta.exists())


if __name__ == "__main__":
    unittest.main()
