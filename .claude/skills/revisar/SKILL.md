---
name: revisar
description: Revisa los cambios pendientes de la Agenda Personal antes de entregarlos (commit, push o entrega del curso) y da un veredicto corto con hallazgos concretos. Úsala cuando pidas "revisa mis cambios", "¿está listo para entregar?" o quieras una revisión del diff. Solo lee: no modifica archivos ni ejecuta pruebas.
argument-hint: [rama base opcional]
allowed-tools: Read Grep Glob Bash(git diff *)
---

## Cambios a revisar

!`git diff HEAD`

## Instrucciones

1. Si el diff de arriba está vacío y se indicó una rama base en `$ARGUMENTS`, compara con ella: `git diff $ARGUMENTS...HEAD`. Si sigue vacío, responde que no hay cambios que revisar y termina.
2. Lee los archivos afectados con Read, Grep y Glob para entender el contexto. No edites nada.
3. Revisa en este orden:
   - **Lógica:** errores, casos borde y regresiones. En este proyecto: dinero siempre en céntimos enteros, fechas en formato fijo y JSON antiguos que deben seguir cargando (los campos nuevos necesitan valor por defecto y su comprobación en `storage.py`).
   - **Seguridad:** secretos escritos, lectura o edición de `.env`, entradas sin validar, errores silenciados, tracebacks enviados al usuario y cambios que debiliten `web.py` (solo `127.0.0.1`, comprobación de `Host`, sin CORS, `textContent` en la página).
   - **Pruebas:** cada cambio de comportamiento debe tener su prueba en `tests/`.
4. No puedes ejecutar las pruebas. En "Pruebas", indica qué archivos de `tests/` cubren los cambios, cuáles faltan y el comando para ejecutarlas: `python -m unittest discover -s tests`.
5. Señala solo problemas que puedas citar con `archivo:línea` del código real. Si no encuentras ninguno, dilo así: no inventes hallazgos para rellenar.

## Formato de la respuesta

En español, máximo 25 líneas en total:

**Veredicto:** aprobado | aprobado con observaciones | requiere cambios
**Pruebas:** no ejecutadas (revisión de solo lectura). Cubren los cambios: … | Faltan: … | Ejecutar: `python -m unittest discover -s tests`
**Hallazgos:**
- `archivo:línea` · severidad (alta, media o baja) · qué pasa · cómo corregirlo

Si no hay hallazgos, escribe: "Sin hallazgos: no encontré problemas en estos cambios."
