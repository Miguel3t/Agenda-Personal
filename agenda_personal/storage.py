"""Persistencia de tareas, gastos, ingresos y eventos en archivos JSON."""
from __future__ import annotations

import json
import os
import tempfile
from dataclasses import asdict, fields
from datetime import datetime
from pathlib import Path

from .gastos import (
    CATEGORIAS_GASTO,
    MONEDAS,
    MONTO_MAXIMO_CENTIMOS,
    TIPO_CAMBIO_ESCALA,
    TIPO_CAMBIO_MAXIMO,
    Gasto,
    convertir_a_soles,
)
from .eventos import ESTADOS_EVENTO, Evento, es_fecha_hora, validar_invitados
from .ingresos import CATEGORIAS_INGRESO, Ingreso
from .tareas import CATEGORIAS, ESTADOS, PLAZO_HORAS, Tarea
from .validacion import validar_fecha

RUTA_DEFECTO = Path("data/tareas.json")
RUTA_GASTOS = Path("data/gastos.json")
RUTA_INGRESOS = Path("data/ingresos.json")
RUTA_EVENTOS = Path("data/eventos.json")
MAX_ARCHIVO = 5 * 1024 * 1024  # 5 MB: muy por encima de cualquier agenda personal


class ErrorDatos(ValueError):
    """El archivo de datos no tiene el formato esperado (corrupto o manipulado)."""


def _leer(ruta) -> list[dict]:
    ruta = Path(ruta)
    if not ruta.exists():
        return []
    try:
        if ruta.stat().st_size > MAX_ARCHIVO:
            raise ErrorDatos(f"{ruta} supera el tamaño máximo de {MAX_ARCHIVO // (1024 * 1024)} MB.")
        with open(ruta, encoding="utf-8") as f:
            datos = json.load(f)
    except (json.JSONDecodeError, UnicodeDecodeError) as e:
        raise ErrorDatos(f"{ruta} no es un JSON válido: {e}") from None
    except RecursionError:
        raise ErrorDatos(f"{ruta} tiene demasiados niveles anidados.") from None
    except OSError as e:
        raise ErrorDatos(f"No se pudo leer {ruta}: {e.strerror or e}") from None
    if not isinstance(datos, list) or not all(isinstance(d, dict) for d in datos):
        raise ErrorDatos(f"{ruta} debe contener una lista de objetos.")
    return datos


def _escribir_atomico(ruta, escribir, newline=None) -> None:
    """Escribe en un temporal y lo reemplaza de una vez: una interrupción no deja el archivo a medias."""
    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    fd, temporal = tempfile.mkstemp(prefix=f".{ruta.name}.", suffix=".tmp", dir=ruta.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline=newline) as f:
            escribir(f)
        os.replace(temporal, ruta)
    except BaseException:
        Path(temporal).unlink(missing_ok=True)
        raise


def escribir_texto_atomico(ruta, texto: str, newline=None) -> None:
    _escribir_atomico(ruta, lambda f: f.write(texto), newline)


def _escribir(items, ruta) -> None:
    _escribir_atomico(ruta, lambda f: json.dump([asdict(i) for i in items], f, ensure_ascii=False, indent=2))


def _es_entero(valor) -> bool:
    return type(valor) is int  # bool es subclase de int: True no es un id ni un monto


def _es_fecha(valor) -> bool:
    """AAAA-MM-DD exacto (validar_fecha también aceptaría '20260101' y lo normalizaría)."""
    try:
        return isinstance(valor, str) and validar_fecha(valor) == valor
    except ValueError:
        return False


def _es_fecha_hora(valor) -> bool:
    try:
        return isinstance(valor, str) and bool(datetime.fromisoformat(valor))
    except ValueError:
        return False


def _ids_unicos(items, ruta) -> None:
    vistos = set()
    for n, item in enumerate(items, 1):
        _comprobar(item.id not in vistos, ruta, n, f"id repetido {item.id}.")
        vistos.add(item.id)


def _construir(clase, d: dict, ruta, posicion: int):
    sobrantes = set(d) - {f.name for f in fields(clase)}
    if sobrantes:
        raise ErrorDatos(f"{ruta}, registro {posicion}: campos desconocidos {sorted(sobrantes)}.")
    try:
        return clase(**d)
    except TypeError as e:
        raise ErrorDatos(f"{ruta}, registro {posicion}: {e}") from None


def _comprobar(condicion: bool, ruta, posicion: int, mensaje: str) -> None:
    if not condicion:
        raise ErrorDatos(f"{ruta}, registro {posicion}: {mensaje}")


def cargar(ruta=RUTA_DEFECTO) -> list[Tarea]:
    tareas = []
    for n, d in enumerate(_leer(ruta), 1):
        t = _construir(Tarea, d, ruta, n)
        _comprobar(_es_entero(t.id), ruta, n, "el id debe ser un entero.")
        for campo in ("titulo", "descripcion", "proyecto"):
            _comprobar(isinstance(getattr(t, campo), str), ruta, n, f"el campo {campo!r} debe ser texto.")
        _comprobar(t.estado in ESTADOS, ruta, n, f"estado desconocido {t.estado!r}.")
        _comprobar(t.prioridad in PLAZO_HORAS, ruta, n, f"prioridad desconocida {t.prioridad!r}.")
        _comprobar(t.categoria in (*CATEGORIAS, "otros"), ruta, n, f"categoría desconocida {t.categoria!r}.")
        _comprobar(_es_fecha_hora(t.creado), ruta, n, "'creado' debe ser una fecha y hora ISO.")
        _comprobar(t.fecha_limite is None or _es_fecha(t.fecha_limite), ruta, n,
                   "'fecha_limite' debe ser null o una fecha AAAA-MM-DD.")
        _comprobar(t.padre_id is None or _es_entero(t.padre_id), ruta, n,
                   "'padre_id' debe ser null o el id de otra tarea.")
        tareas.append(t)
    _ids_unicos(tareas, ruta)
    por_id = {t.id: t for t in tareas}
    for n, t in enumerate(tareas, 1):
        if t.padre_id is None:
            continue
        padre = por_id.get(t.padre_id)
        _comprobar(padre is not None and padre is not t, ruta, n, f"la tarea principal #{t.padre_id} no existe.")
        _comprobar(padre.padre_id is None, ruta, n, "una subtarea no puede tener subtareas (un solo nivel).")
    return tareas


def guardar(tareas: list[Tarea], ruta=RUTA_DEFECTO) -> None:
    _escribir(tareas, ruta)


def _es_monto(valor) -> bool:
    return _es_entero(valor) and 0 < valor <= MONTO_MAXIMO_CENTIMOS


def _cargar_movimientos(clase, categorias, ruta) -> list:
    """Gastos e ingresos comparten formato: monto en soles y, si es en dólares, el original y el tipo de cambio."""
    items = []
    for n, d in enumerate(_leer(ruta), 1):
        m = _construir(clase, d, ruta, n)
        _comprobar(_es_entero(m.id), ruta, n, "el id debe ser un entero.")
        _comprobar(_es_monto(m.monto_centimos), ruta, n,
                   f"el monto debe estar en céntimos enteros, entre 1 y {MONTO_MAXIMO_CENTIMOS}.")
        _comprobar(isinstance(m.nota, str), ruta, n, "la nota debe ser texto.")
        _comprobar(_es_fecha(m.fecha), ruta, n, "la fecha debe ser un texto AAAA-MM-DD.")
        _comprobar(m.categoria in categorias, ruta, n, f"categoría desconocida {m.categoria!r}.")
        _comprobar(m.moneda in MONEDAS, ruta, n, f"moneda desconocida {m.moneda!r}.")
        if m.moneda == "PEN":
            _comprobar(m.monto_original_centimos is None and m.tipo_cambio is None, ruta, n,
                       "un monto en soles no lleva monto original ni tipo de cambio.")
        else:
            _comprobar(_es_monto(m.monto_original_centimos), ruta, n, "falta el monto original en dólares.")
            _comprobar(_es_entero(m.tipo_cambio) and 0 < m.tipo_cambio <= TIPO_CAMBIO_MAXIMO * TIPO_CAMBIO_ESCALA,
                       ruta, n, "el tipo de cambio no es válido.")
            _comprobar(convertir_a_soles(m.monto_original_centimos, m.tipo_cambio) == m.monto_centimos, ruta, n,
                       "el monto en soles no coincide con el monto en dólares por el tipo de cambio.")
        items.append(m)
    _ids_unicos(items, ruta)
    return items


def cargar_gastos(ruta=RUTA_GASTOS) -> list[Gasto]:
    return _cargar_movimientos(Gasto, (*CATEGORIAS_GASTO, "otros"), ruta)


def guardar_gastos(gastos: list[Gasto], ruta=RUTA_GASTOS) -> None:
    _escribir(gastos, ruta)


def cargar_ingresos(ruta=RUTA_INGRESOS) -> list[Ingreso]:
    return _cargar_movimientos(Ingreso, CATEGORIAS_INGRESO, ruta)


def guardar_ingresos(ingresos: list[Ingreso], ruta=RUTA_INGRESOS) -> None:
    _escribir(ingresos, ruta)


def _invitados_validos(invitados) -> bool:
    try:
        return validar_invitados(invitados) == invitados  # ya normalizados al guardarse
    except ValueError:
        return False


def cargar_eventos(ruta=RUTA_EVENTOS) -> list[Evento]:
    eventos = []
    for n, d in enumerate(_leer(ruta), 1):
        e = _construir(Evento, d, ruta, n)
        _comprobar(_es_entero(e.id), ruta, n, "el id debe ser un entero.")
        for campo in ("titulo", "lugar", "descripcion"):
            _comprobar(isinstance(getattr(e, campo), str), ruta, n, f"el campo {campo!r} debe ser texto.")
        _comprobar(es_fecha_hora(e.inicio) and es_fecha_hora(e.fin), ruta, n,
                   "'inicio' y 'fin' deben tener el formato AAAA-MM-DDTHH:MM.")
        _comprobar(e.fin > e.inicio, ruta, n, "el evento debe terminar después de empezar.")
        _comprobar(_invitados_validos(e.invitados), ruta, n, "los invitados deben ser correos válidos y sin repetir.")
        _comprobar(e.estado in ESTADOS_EVENTO, ruta, n, f"estado desconocido {e.estado!r}.")
        eventos.append(e)
    _ids_unicos(eventos, ruta)
    return eventos


def guardar_eventos(eventos: list[Evento], ruta=RUTA_EVENTOS) -> None:
    _escribir(eventos, ruta)


def siguiente_id(items: list) -> int:
    return max((i.id for i in items), default=0) + 1
