# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

Agenda Personal: aplicación de línea de comandos e interfaz web local para tareas, eventos, gastos e ingresos. Es el proyecto integrador de un curso. Código, documentación y mensajes están en español; todos los datos son ficticios.

## Comandos

Ejecutar desde esta carpeta: las rutas de datos por defecto (`data/tareas.json`, `data/gastos.json`) son relativas al directorio actual. Requiere Python 3.10 o superior y usa solo la biblioteca estándar; no hay compilación ni linter configurados.

```bash
# Todas las pruebas
python3 -m unittest discover -s tests -v

# Una sola prueba
python3 -m unittest tests.test_tareas.TestVencida.test_hecha_no_vence

# Aplicación: --datos y --gastos van ANTES del subcomando
python3 -m agenda_personal --datos data/tareas.json nueva "Título" "descripción" --limite 2026-02-10
python3 -m agenda_personal --datos data/tareas_demo.json listar

# Interfaz web local (solo 127.0.0.1:8000, usa los JSON de data/)
python3 -m agenda_personal.web

# Lista de verificación de la entrega (16 controles; también ejecuta las pruebas)
python3 scripts/verificar_entrega.py

# Clasificación con Claude (CUESTA DINERO: pedir confirmación antes) y su validación
bash scripts/clasificar.sh
python3 scripts/validar_clasificacion.py clasificacion_resultado.json --minimo 0.75
```

Para probar comandos que escriben (`nueva`, `completar`, `gasto`), no apuntar a los archivos `data/*_demo.json`: se sobrescriben.

## Configuración de Claude Code y automatización

- `.claude/`: `settings.json` (permisos `allow`, `ask` y `deny`, este último protege `.env`; `defaultMode` `default`), hook `hooks/guard.py` (con sus pruebas en `tests/test_guard.py`), reglas por ruta en `rules/`, subagentes `auditor-seguridad` y `clasificador-tareas`, y la skill `/revisar`. Usar `/revisar` antes de un commit. `/sincronizar-agenda` compara Google Calendar con `data/eventos.json` y crea lo que falte tras confirmar; su script `eventos_agenda.py` se prueba en `tests/test_sincronizar_agenda.py`.
- `plugins/agenda-toolkit/` es el plugin del curso copiado dentro del proyecto (`.claude-plugin/marketplace.json` lo publica).
- `.mcp.json`: servidor de GitHub con el token en `${GITHUB_MCP_TOKEN}`. Nunca escribir tokens.
- `scripts/clasificar.sh` usa `docs/REGLAS_CLASIFICACION.md` (fuente única) y mantiene los topes `--max-turns` y `--max-budget-usd`. El workflow `clasificacion.yml` es solo manual; `pruebas.yml` corre en cada push.
- Decisiones en `docs/DECISIONES.md`; riesgos y costos en `docs/RIESGOS_Y_COSTOS.md`.

## Arquitectura

- `cli.py` orquesta cada comando: carga el JSON completo, aplica la lógica y reescribe el archivo entero. `tareas.py`, `gastos.py` y `calendario.py` no acceden a disco.
- `web.py` hace lo mismo para la API JSON y sirve `web/index.html` (en la raíz, no dentro del paquete). Es de un solo hilo para que dos peticiones no reescriban el JSON a la vez. Rechaza un `Host` ajeno (403), los POST sin `application/json` (415) y los cuerpos de más de 64 KB (413). Las pruebas usan `crear_servidor(..., puerto=0)` con una carpeta temporal.
- Subtareas: `Tarea.padre_id` admite un solo nivel (`validar_padre`), y una tarea principal no se completa con subtareas pendientes. `/api/resumen` devuelve dos bloques separados, `finanzas` y `calendarizacion`.
- Eventos (`eventos.py`, `data/eventos.json`, junto a las tareas): `inicio`/`fin` en `AAAA-MM-DDTHH:MM` (se comparan como texto), invitados normalizados a minúsculas y sin repetir. Cancelar (`estado="cancelado"`, reversible) no es eliminar.
- `storage.py` serializa las dataclasses con `asdict` y las reconstruye con `Tarea(**d)` / `Gasto(**d)`. Por eso, un campo nuevo necesita valor por defecto para poder leer los JSON existentes, y renombrar uno los rompe. `cargar` y `cargar_gastos` validan el tipo y el formato de cada campo, los ids repetidos y el tamaño del archivo (5 MB): un campo nuevo también necesita su comprobación ahí.
- La categoría y la prioridad se calculan solo en `crear_tarea`, no al cargar. `data/tareas_demo.json` no las incluye a propósito (se usa para la clasificación automática de la Sesión 7), así que al listarlo todo aparece como `otros` / `media`.
- La clasificación por palabras clave devuelve la primera categoría que coincide, por lo que importa el orden de los diccionarios `CATEGORIAS` y `CATEGORIAS_GASTO`. Compara subcadenas, no palabras completas.
- El dinero se maneja siempre en céntimos enteros; `a_centimos` y `formato_soles` son los puntos de conversión. Gastos e ingresos (`ingresos.py`, `data/ingresos.json`) pueden estar en dólares: se guardan el monto original, el tipo de cambio que escribe el usuario (entero en diezmilésimas) y `monto_centimos` ya convertido a soles con `calcular_montos`, que es lo que suman los resúmenes. `storage` comprueba al cargar que esa conversión cuadre.
- `vencida`, `horas_transcurridas` y `exportar_ics` aceptan `ahora` como parámetro opcional para poder probarlas con una hora fija.

La subcarpeta `agenda-personal/` (con guion) es un esqueleto independiente, con su propio repositorio git y el paquete `proyecto_personal`. La aplicación es `agenda_personal/` (con guion bajo).

## Defectos sembrados

La aplicación contiene defectos intencionales de lógica, validación, seguridad y manejo de errores, que el alumno debe descubrir durante las sesiones. Algunos están marcados con el comentario `Problema sembrado`. No corregirlos de paso al hacer otra tarea: informar y corregir solo cuando se pida.

El README dice que fallan 3 pruebas al inicio del curso. En esta copia ya pasan todas, así que un fallo es una regresión.
