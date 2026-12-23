#!/usr/bin/env python3
"""Hook SessionStart: la sesión empieza con el estado de la agenda.

Ejecuta `python -m agenda_personal resumen` en la carpeta del proyecto e imprime el
resultado; Claude Code añade esa salida al contexto. Nunca bloquea la sesión: si el
comando falla, avisa por stderr y termina con código 0. Solo biblioteca estándar.
"""
import os
import subprocess
import sys
from pathlib import Path

TIEMPO_MAXIMO = 20  # segundos


def main() -> int:
    # Claude Code lee la salida como UTF-8; en Windows Python usaría la codificación de la consola (cp1252).
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    proyecto = Path(os.environ.get("CLAUDE_PROJECT_DIR") or ".")
    try:
        r = subprocess.run(
            [sys.executable, "-m", "agenda_personal", "resumen"],
            cwd=proyecto, capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=TIEMPO_MAXIMO, env={**os.environ, "PYTHONIOENCODING": "utf-8"},
        )
    except (OSError, subprocess.TimeoutExpired) as e:
        print(f"contexto_agenda: no se pudo obtener el resumen ({e}).", file=sys.stderr)
        return 0

    if r.returncode != 0:
        detalle = (r.stderr or r.stdout).strip().splitlines()
        print("contexto_agenda: el resumen falló: " + (detalle[-1] if detalle else f"código {r.returncode}"),
              file=sys.stderr)
        return 0

    print("Estado de la Agenda Personal al iniciar la sesión (python -m agenda_personal resumen):")
    print(r.stdout.strip())
    return 0


if __name__ == "__main__":
    sys.exit(main())
