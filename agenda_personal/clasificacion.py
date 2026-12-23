"""Validación y evaluación de la clasificación automática de tareas."""
from __future__ import annotations

CATEGORIAS = {"trabajo", "estudio", "hogar", "finanzas", "otros"}
PRIORIDADES = {"critica", "alta", "media", "baja"}
CAMPOS = {"id", "categoria", "prioridad", "motivo", "requiere_atencion"}


def validar_estructura(salida: dict) -> list[str]:
    """Devuelve la lista de errores de estructura (vacía si todo está bien)."""
    errores: list[str] = []
    tareas = salida.get("tareas")
    if not isinstance(tareas, list) or not tareas:
        return ["Falta la lista 'tareas' o está vacía"]
    for i, t in enumerate(tareas):
        faltan = CAMPOS - set(t)
        if faltan:
            errores.append(f"Tarea en posición {i}: faltan campos {sorted(faltan)}")
            continue
        if t["categoria"] not in CATEGORIAS:
            errores.append(f"Tarea {t['id']}: categoría inválida '{t['categoria']}'")
        if t["prioridad"] not in PRIORIDADES:
            errores.append(f"Tarea {t['id']}: prioridad inválida '{t['prioridad']}'")
    return errores


def exactitud(salida: dict, esperado: list[dict]) -> dict:
    """Compara la salida con la clasificación esperada (conjunto de referencia)."""
    por_id = {t["id"]: t for t in salida.get("tareas", [])}
    total = len(esperado)
    aciertos_cat = aciertos_pri = faltantes = 0
    for e in esperado:
        t = por_id.get(e["id"])
        if t is None:
            faltantes += 1
            continue
        aciertos_cat += t["categoria"] == e["categoria"]
        aciertos_pri += t["prioridad"] == e["prioridad"]
    return {
        "total": total,
        "faltantes": faltantes,
        "exactitud_categoria": aciertos_cat / total if total else 0.0,
        "exactitud_prioridad": aciertos_pri / total if total else 0.0,
    }
