# Agenda Personal (repositorio de práctica)

Aplicación pequeña en Python (solo biblioteca estándar) para llevar tareas, calendario y gastos personales.
Todos los datos son ficticios. Es el repositorio sobre el que se construye el proyecto integrador del curso.

## Requisitos
- Python 3.10 o superior.
- Git.
- Claude Code instalado (se instala en la Sesión 1).

## Uso rápido
```bash
python3 -m agenda_personal --datos data/tareas.json nueva "Enviar informe" "informe para el cliente" --limite 2026-02-10
python3 -m agenda_personal --datos data/tareas.json listar
python3 -m agenda_personal --datos data/tareas.json completar 1
python3 -m agenda_personal gasto 12.50 "almuerzo en el mercado"
python3 -m agenda_personal resumen
python3 -m agenda_personal exportar agenda.ics     # se importa en Google Calendar
```

## Pruebas
```bash
python3 -m unittest discover -s tests -v
```
Al inicio del curso **fallan 3 pruebas** a propósito. Corregirlas es la primera tarea de la Sesión 1.

## Estructura
| Ruta | Contenido |
|---|---|
| `agenda_personal/tareas.py` | Reglas de negocio: clasificar, prioridad, plazo |
| `agenda_personal/gastos.py` | Gastos en céntimos, resumen por categoría y presupuesto |
| `agenda_personal/calendario.py` | Exportación de tareas con fecha a `.ics` |
| `agenda_personal/storage.py` | Lectura y escritura de tareas y gastos en JSON |
| `agenda_personal/cli.py` | Comandos `nueva`, `listar`, `completar`, `gasto`, `resumen` y `exportar` |
| `agenda_personal/notificaciones.py` | Recordatorio simulado |
| `agenda_personal/config.py` | Configuración |
| `data/tareas_demo.json` | 12 tareas ficticias para la clasificación automática (Sesión 7) |
| `data/gastos_demo.json` | 6 gastos ficticios |
| `tests/` | Pruebas con `unittest` |

## Problemas sembrados (para el curso)
Este repositorio tiene defectos intencionales de lógica, validación, seguridad y manejo de errores.
No los busques en este archivo: descúbrelos con Claude Code durante las sesiones.
