#!/usr/bin/env python3
"""Hook PreToolUse del proyecto: controles obligatorios que no dependen de CLAUDE.md.

Parte del guard.py del plugin agenda-toolkit y además cubre PowerShell y la lectura de .env.
Lee el evento en JSON por stdin. Para objetar imprime la decisión en JSON y termina
con código 0; si no hay nada que objetar, no imprime nada.
"""
import json
import re
import sys
from pathlib import PurePath, PurePosixPath

COMANDOS_BLOQUEADOS = [
    (r"\brm\s+-[a-zA-Z]*r[a-zA-Z]*f|\brm\s+-[a-zA-Z]*f[a-zA-Z]*r", "rm recursivo y forzado"),
    (r"\bRemove-Item\b(?=.*-Recurse)(?=.*-Force)", "Remove-Item recursivo y forzado"),
    (r"\brd\s+/s\s+/q|\brmdir\s+/s\s+/q", "borrado recursivo de carpetas"),
    (r"\bgit\s+push\b.*(--force|-f\b)", "git push forzado"),
    (r"\bgit\s+reset\s+--hard", "git reset --hard"),
    (r"(curl|wget|iwr|irm|Invoke-WebRequest|Invoke-RestMethod)\b[^|]*\|\s*(ba)?sh\b", "descargar y ejecutar código"),
    (r"(iwr|irm|Invoke-WebRequest|Invoke-RestMethod)\b[^|]*\|\s*iex\b", "descargar y ejecutar código"),
    (r"(^|[\s;&|(])(cat|type|more|less|head|tail|gc|Get-Content)\s+[\"']?(\S*[\\/])?\.env([\"'\s;&|)]|$)",
     "leer el archivo .env"),
]


def decision(valor: str, motivo: str) -> None:
    print(json.dumps({
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": valor,
            "permissionDecisionReason": motivo,
        }
    }))
    sys.exit(0)


def es_env(ruta: PurePath) -> bool:
    return (ruta.name == ".env" or ruta.name.startswith(".env.")) and ruta.name != ".env.example"


# Datos que solo escribe la aplicación (valida los montos y guarda en céntimos).
DATOS_PROTEGIDOS = {("data", "tareas.json"), ("data", "gastos.json")}


def es_dato_protegido(texto: str) -> bool:
    # Las barras invertidas de Windows se normalizan para que funcione en cualquier sistema.
    partes = PurePosixPath(texto.replace("\\", "/").lower()).parts
    return tuple(partes[-2:]) in DATOS_PROTEGIDOS


def main() -> None:
    datos = json.load(sys.stdin)  # si no es JSON válido, falla: el hook no debe aprobar a ciegas
    herramienta = datos.get("tool_name", "")
    entrada = datos.get("tool_input", {}) or {}

    if herramienta in ("Bash", "PowerShell"):
        comando = entrada.get("command", "")
        for patron, nombre in COMANDOS_BLOQUEADOS:
            if re.search(patron, comando, re.IGNORECASE):
                decision("deny", f"Bloqueado por política del proyecto: {nombre}.")

    if herramienta in ("Read", "Edit", "Write", "NotebookEdit"):
        texto_ruta = entrada.get("file_path", "") or entrada.get("notebook_path", "")
        ruta = PurePath(texto_ruta)
        if es_env(ruta):
            decision("deny", "Bloqueado: los archivos .env no se leen ni se editan desde el agente.")
        if herramienta in ("Edit", "Write") and es_dato_protegido(texto_ruta):
            decision("deny", f"Bloqueado: {ruta.name} solo se modifica con la aplicación "
                             "(python -m agenda_personal ...), que valida los datos.")
        if herramienta != "Read" and ".github" in ruta.parts and "workflows" in ruta.parts:
            decision("ask", "Los workflows de CI requieren revisión humana antes de editarse.")

    sys.exit(0)


if __name__ == "__main__":
    main()
