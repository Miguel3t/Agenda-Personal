#!/usr/bin/env python3
"""Hook PostToolUse: después de editar o escribir un .py, ejecuta las pruebas del proyecto.

Lee el evento en JSON por stdin. Si el archivo no es .py, no hace nada. Si las pruebas
fallan, termina con código 2 y escribe en stderr el resumen del error: Claude Code se lo
muestra a Claude para que lo corrija. Solo biblioteca estándar.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

LINEAS_RESUMEN = 40  # las últimas líneas de unittest: el traceback del fallo y el total
TIEMPO_MAXIMO = 120  # segundos


def main() -> int:
    # Claude Code lee la salida como UTF-8; en Windows Python usaría la codificación de la consola (cp1252).
    sys.stderr.reconfigure(encoding="utf-8")
    try:
        datos = json.load(sys.stdin)
    except (json.JSONDecodeError, UnicodeDecodeError):
        print("pruebas_rapidas: el evento no es JSON válido; no se ejecutaron las pruebas.", file=sys.stderr)
        return 1  # error no bloqueante: Claude Code lo registra y sigue

    entrada = datos.get("tool_input") or {}
    archivo = entrada.get("file_path") or ""
    if not archivo.lower().endswith(".py"):
        return 0

    proyecto = Path(os.environ.get("CLAUDE_PROJECT_DIR") or datos.get("cwd") or ".")
    try:
        r = subprocess.run(
            [sys.executable, "-m", "unittest", "discover", "-s", "tests"],
            cwd=proyecto, capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=TIEMPO_MAXIMO, env={**os.environ, "PYTHONIOENCODING": "utf-8"},
        )
    except subprocess.TimeoutExpired:
        print(f"Las pruebas tardaron más de {TIEMPO_MAXIMO} s tras editar {Path(archivo).name}: "
              "revisa si hay un bucle o una prueba bloqueada.", file=sys.stderr)
        return 2

    if r.returncode == 0:
        return 0

    salida = (r.stderr or r.stdout).strip().splitlines()
    resumen = "\n".join(salida[-LINEAS_RESUMEN:])
    print(f"Las pruebas fallan después de editar {Path(archivo).name}. Corrígelo antes de seguir.\n"
          f"Comando: python -m unittest discover -s tests\n\n{resumen}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
