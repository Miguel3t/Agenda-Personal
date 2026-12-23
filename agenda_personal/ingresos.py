"""Ingresos personales. Mismas reglas de dinero que los gastos (céntimos, soles o dólares)."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Optional

from .gastos import calcular_montos
from .validacion import limpiar_texto, validar_fecha

# La categoría la elige el usuario: no hay clasificación por palabras clave.
CATEGORIAS_INGRESO = ("sueldo", "honorarios", "ventas", "otros")


@dataclass
class Ingreso:
    id: int
    monto_centimos: int  # siempre en soles
    categoria: str
    nota: str
    fecha: str  # AAAA-MM-DD
    moneda: str = "PEN"
    monto_original_centimos: Optional[int] = None  # solo en dólares
    tipo_cambio: Optional[int] = None  # solo en dólares, en diezmilésimas


def registrar_ingreso(
    ingreso_id: int, monto: str, categoria: str, nota: str, fecha: Optional[str] = None,
    moneda: Optional[str] = "PEN", tipo_cambio=None,
) -> Ingreso:
    if categoria not in CATEGORIAS_INGRESO:
        raise ValueError(f"Categoría de ingreso desconocida: {categoria!r}. Usa {', '.join(CATEGORIAS_INGRESO)}.")
    nota = limpiar_texto(nota or "")
    fecha = validar_fecha(fecha, "fecha del ingreso", permitir_futura=False) or date.today().isoformat()
    soles, original, tc = calcular_montos(monto, moneda, tipo_cambio)
    return Ingreso(ingreso_id, soles, categoria, nota, fecha, "PEN" if original is None else "USD", original, tc)


def editar_ingreso(ingreso: Ingreso, monto: str, categoria: str, nota: str, fecha: Optional[str] = None,
                   moneda: Optional[str] = "PEN", tipo_cambio=None) -> Ingreso:
    nuevo = registrar_ingreso(ingreso.id, monto, categoria, nota, fecha, moneda, tipo_cambio)
    ingreso.__dict__.update(nuevo.__dict__)
    return ingreso
