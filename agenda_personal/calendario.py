"""Exportación de tareas a un archivo .ics (se importa en Google Calendar)."""
from __future__ import annotations

from datetime import date, datetime
from typing import Optional

from .tareas import Tarea
from .validacion import CONTROL, quitar_invisibles


def _escapar(texto: str) -> str:
    """Escapa un texto para el .ics. Un \\r o \\n crudo permitiría inyectar propiedades."""
    texto = quitar_invisibles(texto).replace("\r\n", "\n").replace("\r", "\n")
    texto = (
        texto.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,")
        .replace("\n", "\\n")
    )
    return CONTROL.sub("", texto)


def _dia(fecha_limite: str) -> Optional[str]:
    try:
        return date.fromisoformat(str(fecha_limite)[:10]).strftime("%Y%m%d")
    except ValueError:
        return None


def exportar_ics(tareas: list[Tarea], ahora: Optional[datetime] = None) -> str:
    """Devuelve el texto de un calendario con un evento por tarea pendiente con fecha límite."""
    sello = (ahora or datetime.now()).strftime("%Y%m%dT%H%M%S")
    lineas = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Agenda Personal//ES"]
    for t in tareas:
        dia = _dia(t.fecha_limite) if t.fecha_limite else None
        if t.estado == "hecha" or dia is None:  # sin fecha o con fecha inválida
            continue
        lineas += [
            "BEGIN:VEVENT",
            f"UID:tarea-{t.id}@agenda-personal.local",
            f"DTSTAMP:{sello}",
            f"DTSTART;VALUE=DATE:{dia}",
            f"SUMMARY:{_escapar(t.titulo)}",
            f"DESCRIPTION:{_escapar(t.descripcion)}",
            "END:VEVENT",
        ]
    lineas.append("END:VCALENDAR")
    return "\r\n".join(lineas) + "\r\n"
