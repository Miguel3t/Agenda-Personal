#!/usr/bin/env python3
"""Valida la salida del clasificación y mide su exactitud contra el conjunto esperado.

Uso: python3 scripts/validar_clasificacion.py clasificacion_resultado.json [--esperado data/clasificacion_esperada.json] [--minimo 0.75]
Termina con código 1 si la estructura es inválida o la exactitud no llega al mínimo.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from agenda_personal.clasificacion import exactitud, validar_estructura  # noqa: E402


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("salida")
    p.add_argument("--esperado", default="data/clasificacion_esperada.json")
    p.add_argument("--minimo", type=float, default=0.75)
    args = p.parse_args()

    salida = json.loads(Path(args.salida).read_text(encoding="utf-8"))
    errores = validar_estructura(salida)
    if errores:
        print("Estructura inválida:")
        for e in errores:
            print(f" - {e}")
        return 1

    esperado = json.loads(Path(args.esperado).read_text(encoding="utf-8"))
    r = exactitud(salida, esperado)
    print(
        f"Tareas: {r['total']} | faltantes: {r['faltantes']} | "
        f"exactitud categoría: {r['exactitud_categoria']:.0%} | "
        f"exactitud prioridad: {r['exactitud_prioridad']:.0%}"
    )
    if min(r["exactitud_categoria"], r["exactitud_prioridad"]) < args.minimo or r["faltantes"]:
        print(f"No alcanza el mínimo de {args.minimo:.0%} o faltan tareas.")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
