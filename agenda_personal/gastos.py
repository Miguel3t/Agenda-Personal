"""Control de gastos personales. Los montos se guardan en céntimos (enteros).

Un movimiento en dólares guarda el monto original, el tipo de cambio que escribió
el usuario y el monto ya convertido a soles en 'monto_centimos', que es el que se
suma en los resúmenes. ingresos.py reutiliza estas funciones de dinero.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Optional

from .validacion import limpiar_texto, validar_fecha

MONTO_MAXIMO_CENTIMOS = 10_000_000  # S/ 100 000 por gasto

MONEDAS = ("PEN", "USD")
TIPO_CAMBIO_ESCALA = 10_000  # el tipo de cambio se guarda en diezmilésimas: 3.7512 -> 37512
TIPO_CAMBIO_MAXIMO = Decimal("20")

CATEGORIAS_GASTO = {
    "comida": ["almuerzo", "cena", "mercado", "restaurante", "comida"],
    "transporte": ["taxi", "bus", "gasolina", "pasaje"],
    "servicios": ["luz", "agua", "internet", "teléfono", "telefono"],
    "ocio": ["cine", "juego", "concierto", "streaming"],
}


@dataclass
class Gasto:
    id: int
    monto_centimos: int  # siempre en soles
    categoria: str
    nota: str
    fecha: str  # AAAA-MM-DD
    moneda: str = "PEN"
    monto_original_centimos: Optional[int] = None  # solo en dólares
    tipo_cambio: Optional[int] = None  # solo en dólares, en diezmilésimas


class MovimientoNoEncontrado(ValueError):
    """No hay ningún gasto o ingreso con el id pedido."""


def buscar_movimiento(items: list, item_id: int, nombre: str = "gasto"):
    item = next((i for i in items if i.id == item_id), None)
    if item is None:
        raise MovimientoNoEncontrado(f"No existe el {nombre} #{item_id}.")
    return item


def clasificar_gasto(nota: str) -> str:
    """Devuelve la categoría del gasto según palabras clave de la nota."""
    t = nota.lower()
    for categoria, palabras in CATEGORIAS_GASTO.items():
        if any(p in t for p in palabras):
            return categoria
    return "otros"


def _decimal(texto, mensaje: str) -> Decimal:
    try:
        valor = Decimal(str(texto).strip().replace(",", "."))
    except InvalidOperation:
        raise ValueError(f"{mensaje}: {texto!r}") from None
    if not valor.is_finite():  # NaN, sNaN, Infinity
        raise ValueError(f"{mensaje}: {texto!r}")
    return valor


def a_centimos(monto: str) -> int:
    """Convierte un monto en soles (por ejemplo '12.50') a céntimos enteros."""
    valor = _decimal(monto, "Monto inválido")
    if valor.normalize().as_tuple().exponent < -2:  # "12.500" vale, "12.505" no
        raise ValueError(f"El monto admite como máximo dos decimales: {monto!r}")
    if valor <= 0:
        raise ValueError("El monto debe ser mayor que cero")
    # Se compara antes de multiplicar: con '1e999999' el producto desbordaría Decimal
    # (decimal.Overflow no es ValueError) o crearía un entero enorme.
    if valor > Decimal(MONTO_MAXIMO_CENTIMOS) / 100:
        raise ValueError(f"El monto supera el máximo permitido ({formato_soles(MONTO_MAXIMO_CENTIMOS)})")
    return int(valor * 100)


def a_tipo_cambio(texto) -> int:
    """Convierte el tipo de cambio escrito por el usuario ('3.75') a diezmilésimas (37500)."""
    valor = _decimal(texto, "Tipo de cambio inválido")
    if valor.normalize().as_tuple().exponent < -4:
        raise ValueError(f"El tipo de cambio admite como máximo cuatro decimales: {texto!r}")
    if valor <= 0:
        raise ValueError("El tipo de cambio debe ser mayor que cero")
    if valor > TIPO_CAMBIO_MAXIMO:
        raise ValueError(f"El tipo de cambio no puede superar {TIPO_CAMBIO_MAXIMO}: {texto!r}")
    return int(valor * TIPO_CAMBIO_ESCALA)


def convertir_a_soles(centimos_usd: int, tipo_cambio: int) -> int:
    """Céntimos de dólar a céntimos de sol, redondeando al céntimo más cercano."""
    soles = Decimal(centimos_usd) * Decimal(tipo_cambio) / TIPO_CAMBIO_ESCALA
    return int(soles.quantize(Decimal(1), rounding=ROUND_HALF_UP))


def calcular_montos(monto, moneda: Optional[str] = "PEN",
                    tipo_cambio=None) -> tuple[int, Optional[int], Optional[int]]:
    """Devuelve (céntimos en soles, céntimos originales, tipo de cambio) ya validados."""
    moneda = (moneda or "PEN").strip().upper()
    if moneda not in MONEDAS:
        raise ValueError(f"Moneda no admitida: {moneda!r}. Usa {' o '.join(MONEDAS)}.")
    centimos = a_centimos(monto)
    sin_tipo = tipo_cambio is None or str(tipo_cambio).strip() == ""
    if moneda == "PEN":
        if not sin_tipo:
            raise ValueError("Solo los montos en dólares llevan tipo de cambio.")
        return centimos, None, None
    if sin_tipo:
        raise ValueError("Para un monto en dólares escribe el tipo de cambio (soles por dólar).")
    tc = a_tipo_cambio(tipo_cambio)
    soles = convertir_a_soles(centimos, tc)
    if soles <= 0:
        raise ValueError("El monto convertido a soles debe ser mayor que cero.")
    if soles > MONTO_MAXIMO_CENTIMOS:
        raise ValueError(f"El monto convertido supera el máximo permitido ({formato_soles(MONTO_MAXIMO_CENTIMOS)})")
    return soles, centimos, tc


def _categoria_gasto(categoria: Optional[str], nota: str) -> str:
    if categoria is None or categoria == "":
        return clasificar_gasto(nota)
    if categoria not in (*CATEGORIAS_GASTO, "otros"):
        raise ValueError(f"Categoría de gasto desconocida: {categoria!r}.")
    return categoria


def registrar_gasto(
    gasto_id: int, monto: str, nota: str, fecha: Optional[str] = None,
    moneda: Optional[str] = "PEN", tipo_cambio=None, categoria: Optional[str] = None,
) -> Gasto:
    """Crea un gasto. Sin categoría, se clasifica a partir de su nota."""
    nota = limpiar_texto(nota or "")
    fecha = validar_fecha(fecha, "fecha del gasto", permitir_futura=False) or date.today().isoformat()
    soles, original, tc = calcular_montos(monto, moneda, tipo_cambio)
    return Gasto(gasto_id, soles, _categoria_gasto(categoria, nota), nota, fecha,
                 "PEN" if original is None else "USD", original, tc)


def editar_gasto(gasto: Gasto, monto: str, nota: str, fecha: Optional[str] = None,
                 moneda: Optional[str] = "PEN", tipo_cambio=None, categoria: Optional[str] = None) -> Gasto:
    """Reemplaza los datos del gasto con las mismas validaciones que al registrarlo."""
    nuevo = registrar_gasto(gasto.id, monto, nota, fecha, moneda, tipo_cambio, categoria)
    gasto.__dict__.update(nuevo.__dict__)
    return gasto


def resumen_por_categoria(gastos: list, anio: int, mes: int) -> dict[str, int]:
    """Suma los movimientos del mes por categoría (en céntimos de sol). Sirve también para ingresos."""
    prefijo = f"{anio:04d}-{mes:02d}"
    total: dict[str, int] = {}
    for g in gastos:
        if g.fecha.startswith(prefijo):
            total[g.categoria] = total.get(g.categoria, 0) + g.monto_centimos
    return total


def excede_presupuesto(gastos: list[Gasto], anio: int, mes: int, limite: int) -> bool:
    """Indica si el gasto del mes supera el límite (en céntimos)."""
    return sum(resumen_por_categoria(gastos, anio, mes).values()) > limite


def formato_soles(centimos: int) -> str:
    signo = "-" if centimos < 0 else ""
    centimos = abs(centimos)
    return f"{signo}S/ {centimos // 100}.{centimos % 100:02d}"


def formato_dolares(centimos: int) -> str:
    return f"US$ {centimos // 100}.{centimos % 100:02d}"


def formato_tipo_cambio(tipo_cambio: int) -> str:
    return f"{tipo_cambio // TIPO_CAMBIO_ESCALA}.{tipo_cambio % TIPO_CAMBIO_ESCALA:04d}"
