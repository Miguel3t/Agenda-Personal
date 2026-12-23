"""Validaciones compartidas de textos y fechas que llegan del usuario o de los archivos."""
from __future__ import annotations

import re
import unicodedata
from datetime import date
from typing import Optional

# Caracteres de control (incluye \r, \n, \t y las secuencias ANSI que empiezan con ESC).
CONTROL = re.compile(r"[\x00-\x1f\x7f-\x9f]")

MAX_TITULO = 200
MAX_TEXTO = 2000


def quitar_invisibles(texto: str) -> str:
    """Quita los caracteres Unicode de formato (categoría Cf): cambios de dirección
    como U+202E, espacios de ancho cero, U+FEFF... Sirven para disfrazar un texto
    en la terminal o en el calendario."""
    return "".join(c for c in str(texto) if unicodedata.category(c) != "Cf")


def limpiar_texto(texto: str, maximo: int = MAX_TEXTO) -> str:
    """Quita caracteres de control e invisibles y espacios sobrantes, y recorta al máximo indicado."""
    return " ".join(CONTROL.sub(" ", quitar_invisibles(texto)).split())[:maximo]


def validar_fecha(texto: Optional[str], campo: str = "fecha",
                  hoy: Optional[date] = None, permitir_futura: bool = True) -> Optional[str]:
    """Devuelve la fecha en formato AAAA-MM-DD o lanza ValueError con un mensaje claro."""
    if texto is None:
        return None
    try:
        fecha = date.fromisoformat(str(texto).strip())
    except ValueError:
        raise ValueError(f"La {campo} debe tener el formato AAAA-MM-DD: {texto!r}") from None
    if not permitir_futura and fecha > (hoy or date.today()):
        raise ValueError(f"La {campo} no puede ser futura: {fecha.isoformat()}")
    return fecha.isoformat()
