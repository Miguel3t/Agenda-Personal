---
paths:
  - "agenda_personal/gastos.py"
  - "agenda_personal/ingresos.py"
  - "agenda_personal/eventos.py"
  - "agenda_personal/tareas.py"
  - "agenda_personal/storage.py"
  - "data/**"
---

# Dinero y datos guardados

- El dinero va siempre en céntimos enteros; el tipo de cambio en diezmilésimas (entero). Nunca usar `float` para montos: convertir con `a_centimos`, `a_tipo_cambio` y `calcular_montos`.
- `monto_centimos` está siempre en soles. Un movimiento en dólares guarda además `monto_original_centimos` y `tipo_cambio`, y `storage` comprueba al cargar que la conversión cuadre.
- Un campo nuevo en una dataclass necesita valor por defecto (los JSON existentes deben seguir cargando) y su comprobación en la función `cargar_*` de `storage.py`.
- Los valores permitidos (categorías, monedas, estados) se definen una sola vez en su módulo. Las categorías de tareas se repiten en `clasificacion.py` y en `scripts/clasificacion_schema.json`: si cambian, actualizar los tres.
- Los datos son ficticios. No usar los archivos `data/*_demo.json` para probar comandos que escriben: se sobrescriben.
- Hay defectos sembrados del curso (por ejemplo, la clasificación por subcadenas). No corregirlos de paso: informar y corregir solo si se pide.
