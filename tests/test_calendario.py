import unittest
from datetime import datetime

from agenda_personal.calendario import exportar_ics
from agenda_personal.tareas import Tarea


class TestCalendario(unittest.TestCase):
    def test_exporta_solo_tareas_pendientes_con_fecha(self):
        tareas = [
            Tarea(1, "Pagar la luz", "febrero", "personal", fecha_limite="2026-02-10"),
            Tarea(2, "Sin fecha", "x", "personal"),
            Tarea(3, "Ya hecha", "x", "personal", estado="hecha", fecha_limite="2026-02-11"),
        ]
        ics = exportar_ics(tareas, ahora=datetime(2026, 2, 1, 8, 0, 0))
        self.assertEqual(ics.count("BEGIN:VEVENT"), 1)
        self.assertIn("DTSTART;VALUE=DATE:20260210", ics)
        self.assertTrue(ics.startswith("BEGIN:VCALENDAR\r\n"))

    def test_escapa_caracteres_especiales(self):
        t = Tarea(1, "Comprar pan, leche; café", "x", "personal", fecha_limite="2026-02-10")
        self.assertIn("SUMMARY:Comprar pan\\, leche\\; café", exportar_ics([t]))


if __name__ == "__main__":
    unittest.main()
