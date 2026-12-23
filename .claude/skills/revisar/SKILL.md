---
name: revisar
description: Revisa los cambios pendientes de la Agenda Personal (o de un pull request) en busca de errores de lógica, riesgos de seguridad y pruebas faltantes, y entrega un informe corto. Úsala cuando pidan revisar cambios, un diff o un PR, y antes de un commit.
argument-hint: [rama base opcional, por ejemplo origin/main]
allowed-tools: Read Grep Glob Bash(git diff *) Bash(git status *) Bash(git log *) Bash(python -m unittest *) Bash(python3 -m unittest *) Bash(python scripts/verificar_entrega.py) Bash(python3 scripts/verificar_entrega.py)
---

## Cambios a revisar

Estado: !`git status --short 2>/dev/null || echo "(no es un repositorio git: revisa los archivos indicados por el usuario)"`

Cambios locales: !`git diff HEAD 2>/dev/null || true`

## Instrucciones

1. Si no hay cambios locales, compara con la rama base: `git diff $ARGUMENTS...HEAD` (si no se indicó rama, usa `origin/main`).
2. Ejecuta las pruebas con `python -m unittest discover -s tests` y anota el resultado. Si alguna falla de forma intermitente, trátalo como un fallo.
3. Ejecuta `python scripts/verificar_entrega.py` y anota los controles que falten.
4. Revisa los cambios con estos criterios, en este orden:
   - **Lógica:** errores, casos borde y regresiones (dinero en céntimos, fechas en formato fijo, datos antiguos que deben seguir cargando).
   - **Seguridad:** credenciales en el código, entradas sin validar, errores silenciados, cambios en la seguridad de `web.py`.
   - **Pruebas:** cada cambio de lógica debe tener su prueba.
5. Para una revisión de seguridad a fondo, delega en el subagente `auditor-seguridad`.
6. No modifiques archivos. Solo informa.

## Formato del informe

En español, máximo 25 líneas:

- **Veredicto:** aprobado / aprobado con observaciones / requiere cambios.
- **Pruebas y entrega:** resultado de las pruebas y de `verificar_entrega.py`.
- **Hallazgos:** lista con `archivo:línea`, severidad (alta, media, baja) y qué corregir.
- **Pruebas faltantes:** casos que conviene agregar.

Si no encuentras problemas, dilo claramente y no inventes hallazgos.
