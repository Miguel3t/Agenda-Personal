"""Lógica de negocio de la agenda personal.

Este archivo contiene defectos sembrados a propósito para el curso.
Los participantes los encuentran y corrigen con Claude Code.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional

from .validacion import MAX_TITULO, limpiar_texto, validar_fecha

ESTADOS = ("pendiente", "hecha")

CATEGORIAS = {
    "trabajo": ["reunión", "reunion", "informe", "cliente", "correo", "proveedor"],
    "estudio": ["curso", "examen", "clase", "estudiar", "leer", "sustentación"],
    "hogar": ["compras", "limpieza", "limpiar", "reparar", "casa", "mudanza"],
    "finanzas": ["pagar", "factura", "banco", "presupuesto", "tarjeta"],
}

# Horas máximas para atender una tarea sin fecha límite, según su prioridad.
PLAZO_HORAS = {"critica": 2, "alta": 4, "media": 8, "baja": 24}


@dataclass
class Tarea:
    id: int
    titulo: str
    descripcion: str
    proyecto: str
    categoria: str = "otros"
    prioridad: str = "media"
    estado: str = "pendiente"
    creado: str = field(
        default_factory=lambda: datetime.now().isoformat(timespec="seconds")
    )
    fecha_limite: Optional[str] = None
    padre_id: Optional[int] = None  # id de la tarea principal si es una subtarea


def clasificar(texto: str) -> str:
    """Devuelve la categoría según palabras clave del texto."""
    t = texto.lower()
    for categoria, palabras in CATEGORIAS.items():
        if any(p in t for p in palabras):
            return categoria
    return "otros"


def calcular_prioridad(categoria: str, texto: str) -> str:
    """Define la prioridad a partir de la categoría y de palabras de urgencia."""
    t = texto.lower()
    if "urgente" in t or "hoy mismo" in t:
        return "critica"
    if categoria in ("trabajo", "finanzas"):
        return "alta"
    if categoria == "otros":
        return "baja"
    return "media"


def crear_tarea(
    tarea_id: int,
    titulo: str,
    descripcion: str,
    proyecto: str,
    fecha_limite: Optional[str] = None,
    padre_id: Optional[int] = None,
) -> Tarea:
    """Crea una tarea clasificada y con prioridad.

    Si es una subtarea, quien llama comprueba antes 'padre_id' con validar_padre()."""
    titulo, descripcion, fecha_limite = _normalizar(titulo, descripcion, fecha_limite)
    proyecto = limpiar_texto(proyecto or "", MAX_TITULO) or "personal"
    categoria, prioridad = _clasificacion(titulo, descripcion)
    return Tarea(
        tarea_id, titulo, descripcion, proyecto, categoria, prioridad,
        fecha_limite=fecha_limite, padre_id=padre_id,
    )


def _normalizar(titulo, descripcion, fecha_limite) -> tuple[str, str, Optional[str]]:
    """Limpia y valida los textos y la fecha que el usuario puede escribir o editar."""
    titulo = limpiar_texto(titulo or "", MAX_TITULO)
    if not titulo:
        raise ValueError("El título de la tarea no puede estar vacío.")
    return titulo, limpiar_texto(descripcion or ""), validar_fecha(fecha_limite, "fecha límite")


def _clasificacion(titulo: str, descripcion: str) -> tuple[str, str]:
    texto = f"{titulo} {descripcion}"
    categoria = clasificar(texto)
    return categoria, calcular_prioridad(categoria, texto)


class TareaNoEncontrada(ValueError):
    """No hay ninguna tarea con el id pedido."""


def buscar_tarea(tareas: list[Tarea], tarea_id: int) -> Tarea:
    tarea = next((t for t in tareas if t.id == tarea_id), None)
    if tarea is None:
        raise TareaNoEncontrada(f"No existe la tarea #{tarea_id}.")
    return tarea


def subtareas(tareas: list[Tarea], tarea_id: int) -> list[Tarea]:
    return [t for t in tareas if t.padre_id == tarea_id]


def validar_padre(tareas: list[Tarea], padre_id: Optional[int]) -> Optional[int]:
    """Comprueba que la tarea principal exista y no sea a su vez una subtarea (un solo nivel)."""
    if padre_id is None:
        return None
    if type(padre_id) is not int:
        raise ValueError("La tarea principal debe indicarse con su id numérico.")
    padre = next((t for t in tareas if t.id == padre_id), None)
    if padre is None:
        raise ValueError(f"No existe la tarea principal #{padre_id}.")
    if padre.padre_id is not None:
        raise ValueError(f"La tarea #{padre_id} ya es una subtarea: solo se admite un nivel.")
    return padre_id


def editar_tarea(tarea: Tarea, titulo: str, descripcion: str, fecha_limite: Optional[str]) -> Tarea:
    """Cambia título, descripción y fecha límite; recalcula categoría y prioridad como al crear."""
    tarea.titulo, tarea.descripcion, tarea.fecha_limite = _normalizar(titulo, descripcion, fecha_limite)
    tarea.categoria, tarea.prioridad = _clasificacion(tarea.titulo, tarea.descripcion)
    return tarea


def completar_tarea(tareas: list[Tarea], tarea_id: int) -> Tarea:
    """Marca como hecha la tarea con ese id y la devuelve (no guarda en disco).

    Una tarea principal no se completa mientras tenga subtareas pendientes."""
    tarea = buscar_tarea(tareas, tarea_id)
    pendientes = [s.id for s in subtareas(tareas, tarea_id) if s.estado != "hecha"]
    if pendientes:
        lista = ", ".join(f"#{i}" for i in pendientes)
        raise ValueError(f"La tarea #{tarea_id} tiene subtareas pendientes ({lista}): complétalas primero.")
    tarea.estado = "hecha"
    return tarea


def horas_transcurridas(tarea: Tarea, ahora: Optional[datetime] = None) -> int:
    """Horas enteras desde que se creó la tarea."""
    ahora = ahora or datetime.now()
    delta = ahora - datetime.fromisoformat(tarea.creado)
    return int(delta.total_seconds() // 3600)


def vencida(tarea: Tarea, ahora: Optional[datetime] = None) -> bool:
    """Indica si la tarea superó su fecha límite (o su plazo por prioridad)."""
    if tarea.estado == "hecha":
        return False
    ahora = ahora or datetime.now()
    if tarea.fecha_limite:
        return ahora.date().isoformat() > tarea.fecha_limite[:10]
    plazo = PLAZO_HORAS.get(tarea.prioridad, max(PLAZO_HORAS.values()))
    return horas_transcurridas(tarea, ahora) >= plazo
