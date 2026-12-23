---
name: revisar
description: Revisa los cambios pendientes o de un pull request en busca de errores de lógica, riesgos de seguridad y pruebas faltantes, y entrega un informe corto. Úsala cuando pidan revisar cambios, un diff o un PR.
argument-hint: [rama base opcional, por ejemplo origin/main]
allowed-tools: Read Grep Glob Bash(git diff *) Bash(git status *) Bash(git log *) Bash(python3 -m unittest *)
---

## Cambios a revisar

Estado: !`git status --short || true`

Cambios locales: !`git diff HEAD || true`

## Instrucciones

1. Si no hay cambios locales, compara con la rama base: `git diff $ARGUMENTS...HEAD` (si no se indicó rama, usa `origin/main`).
2. Ejecuta las pruebas con `python3 -m unittest discover -s tests` y anota el resultado.
3. Revisa los cambios con estos criterios, en este orden:
   - **Lógica:** errores, casos borde y regresiones.
   - **Seguridad:** credenciales en el código, entradas sin validar, errores silenciados.
   - **Pruebas:** cada cambio de lógica debe tener su prueba.
4. No modifiques archivos. Solo informa.

## Formato del informe

Responde en español, máximo 25 líneas:

- **Veredicto:** aprobado / aprobado con observaciones / requiere cambios.
- **Pruebas:** resultado de la ejecución.
- **Hallazgos:** lista con `archivo:línea`, severidad (alta, media, baja) y qué corregir.
- **Pruebas faltantes:** casos que conviene agregar.

Si no encuentras problemas, dilo claramente y no inventes hallazgos.
