# Reglas de clasificación de tareas

Estas reglas definen cómo se clasifica una tarea de la agenda personal. Son la fuente única para el agente de clasificación.

## Categorías
`trabajo` · `estudio` · `hogar` · `finanzas` · `otros`

Se elige la categoría según el **propósito principal** de la tarea, no según una palabra suelta. Ejemplo: "pagar la factura de internet" es `finanzas`, aunque mencione un servicio del hogar.

## Prioridades
| Prioridad | Cuándo se asigna |
|---|---|
| `critica` | El mensaje dice urgente u hoy mismo **y** otra persona o una fecha inmediata dependen de la tarea |
| `alta` | Tareas de `trabajo` o de `finanzas` con compromiso o vencimiento cercano |
| `media` | Tareas de `estudio` y de `hogar` sin urgencia declarada |
| `baja` | Asuntos personales sin fecha ni compromiso (categoría `otros`) |

## Atención inmediata
`requiere_atencion` es `true` cuando la prioridad es `critica`. En los demás casos es `false`.

## Formato de la respuesta
Para cada tarea devuelve: `id`, `categoria`, `prioridad`, `motivo` y `requiere_atencion`.

- `motivo`: máximo 20 palabras, en español, sin datos personales ni montos.
- No inventes información que no esté en la tarea.
- Si la tarea es ambigua, elige la opción más prudente y dilo en el motivo.
