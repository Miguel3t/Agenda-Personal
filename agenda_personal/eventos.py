"""Eventos del calendario local: detalles, invitados (correos ficticios) y estado.

Cancelar un evento no lo borra: queda visible como cancelado y se puede reactivar.
Eliminarlo sí lo quita de la agenda.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional

from .validacion import MAX_TEXTO, MAX_TITULO, limpiar_texto

ESTADOS_EVENTO = ("confirmado", "cancelado")
MAX_INVITADOS = 50
MAX_CORREO = 254
FORMATO_FECHA_HORA = "%Y-%m-%dT%H:%M"  # el mismo que usa <input type="datetime-local">

_CORREO = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_FECHA_HORA = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$")


@dataclass
class Evento:
    id: int
    titulo: str
    inicio: str  # AAAA-MM-DDTHH:MM
    fin: str  # AAAA-MM-DDTHH:MM, posterior al inicio
    lugar: str = ""
    descripcion: str = ""
    invitados: list[str] = field(default_factory=list)
    estado: str = "confirmado"


class EventoNoEncontrado(ValueError):
    """No hay ningún evento con el id pedido."""


def es_fecha_hora(valor) -> bool:
    """AAAA-MM-DDTHH:MM exacto y válido."""
    if not isinstance(valor, str) or not _FECHA_HORA.match(valor):
        return False
    try:
        datetime.strptime(valor, FORMATO_FECHA_HORA)
    except ValueError:
        return False
    return True


def validar_fecha_hora(texto: Optional[str], campo: str) -> str:
    """Acepta 'AAAA-MM-DDTHH:MM' (también con segundos o con espacio) y la devuelve normalizada."""
    if texto is None or str(texto).strip() == "":
        raise ValueError(f"Falta la {campo} del evento.")
    try:
        valor = datetime.fromisoformat(str(texto).strip())
    except ValueError:
        raise ValueError(f"La {campo} debe tener el formato AAAA-MM-DDTHH:MM: {texto!r}") from None
    if valor.tzinfo is not None:
        raise ValueError(f"La {campo} no debe llevar zona horaria: {texto!r}")
    return valor.strftime(FORMATO_FECHA_HORA)


def validar_invitados(invitados) -> list[str]:
    """Lista de correos: se normalizan a minúsculas, sin repetidos y con un máximo de MAX_INVITADOS."""
    if invitados is None:
        return []
    if not isinstance(invitados, list) or not all(isinstance(c, str) for c in invitados):
        raise ValueError("Los invitados deben ser una lista de correos.")
    limpios: list[str] = []
    for correo in invitados:
        correo = correo.strip().lower()
        if not correo:
            continue
        if len(correo) > MAX_CORREO or not _CORREO.match(correo):
            raise ValueError(f"Correo de invitado no válido: {correo[:60]!r}")
        if correo not in limpios:
            limpios.append(correo)
    if len(limpios) > MAX_INVITADOS:
        raise ValueError(f"Un evento admite como máximo {MAX_INVITADOS} invitados.")
    return limpios


def _normalizar(titulo, inicio, fin, lugar, descripcion, invitados) -> dict:
    titulo = limpiar_texto(titulo or "", MAX_TITULO)
    if not titulo:
        raise ValueError("El título del evento no puede estar vacío.")
    inicio = validar_fecha_hora(inicio, "fecha y hora de inicio")
    fin = validar_fecha_hora(fin, "fecha y hora de fin")
    if fin <= inicio:  # el formato fijo permite comparar como texto
        raise ValueError("El evento debe terminar después de empezar.")
    return {
        "titulo": titulo, "inicio": inicio, "fin": fin,
        "lugar": limpiar_texto(lugar or "", MAX_TITULO),
        "descripcion": limpiar_texto(descripcion or "", MAX_TEXTO),
        "invitados": validar_invitados(invitados),
    }


def crear_evento(evento_id: int, titulo: str, inicio: str, fin: str, lugar: str = "",
                 descripcion: str = "", invitados: Optional[list] = None) -> Evento:
    return Evento(evento_id, **_normalizar(titulo, inicio, fin, lugar, descripcion, invitados))


def editar_evento(evento: Evento, titulo: str, inicio: str, fin: str, lugar: str = "",
                  descripcion: str = "", invitados: Optional[list] = None) -> Evento:
    """Cambia detalles e invitados; el estado (confirmado o cancelado) se mantiene."""
    evento.__dict__.update(_normalizar(titulo, inicio, fin, lugar, descripcion, invitados))
    return evento


def buscar_evento(eventos: list[Evento], evento_id: int) -> Evento:
    evento = next((e for e in eventos if e.id == evento_id), None)
    if evento is None:
        raise EventoNoEncontrado(f"No existe el evento #{evento_id}.")
    return evento


def cancelar_evento(evento: Evento) -> Evento:
    if evento.estado == "cancelado":
        raise ValueError(f"El evento #{evento.id} ya está cancelado.")
    evento.estado = "cancelado"
    return evento


def reactivar_evento(evento: Evento) -> Evento:
    if evento.estado != "cancelado":
        raise ValueError(f"El evento #{evento.id} no está cancelado.")
    evento.estado = "confirmado"
    return evento
