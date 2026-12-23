#!/usr/bin/env python3
"""Hook PreToolUse: controles obligatorios que no dependen de CLAUDE.md.

Lee el JSON del evento por stdin. Para bloquear, imprime la decisión en JSON
y termina con código 0. Si no hay nada que objetar, no imprime nada.
"""
import json
import re
import sys
from pathlib import PurePath

BASH_BLOQUEADOS = [
    (r"\brm\s+-[a-zA-Z]*r[a-zA-Z]*f|\brm\s+-[a-zA-Z]*f[a-zA-Z]*r", "rm recursivo y forzado"),
    (r"\bgit\s+push\b.*(--force|-f\b)", "git push forzado"),
    (r"\bgit\s+reset\s+--hard", "git reset --hard"),
    (r"(curl|wget)\b[^|]*\|\s*(ba)?sh", "descargar y ejecutar código"),
]


def decision(valor: str, motivo: str) -> None:
    print(
        json.dumps(
            {
                "hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "permissionDecision": valor,
                    "permissionDecisionReason": motivo,
                }
            }
        )
    )
    sys.exit(0)


def main() -> None:
    datos = json.load(sys.stdin)
    herramienta = datos.get("tool_name", "")
    entrada = datos.get("tool_input", {})

    if herramienta == "Bash":
        comando = entrada.get("command", "")
        for patron, nombre in BASH_BLOQUEADOS:
            if re.search(patron, comando):
                decision("deny", f"Bloqueado por política del proyecto: {nombre}.")

    if herramienta in ("Edit", "Write"):
        ruta = PurePath(entrada.get("file_path", ""))
        nombre = ruta.name
        if (nombre == ".env" or nombre.startswith(".env.")) and nombre != ".env.example":
            decision("deny", "Bloqueado: los archivos .env no se editan desde el agente.")
        if ".github" in ruta.parts and "workflows" in ruta.parts:
            decision("ask", "Los workflows de CI requieren revisión humana antes de editarse.")

    sys.exit(0)


if __name__ == "__main__":
    main()
