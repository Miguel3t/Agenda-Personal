#!/usr/bin/env bash
# Clasifica data/tareas_demo.json con Claude Code en modo no interactivo y valida el resultado.
#
# Uso:   bash scripts/clasificar.sh [salida.json]
# Pide:  sesión iniciada en `claude` o la variable ANTHROPIC_API_KEY.
# Coste: cada ejecución consume la API. Los topes se ajustan con variables de entorno:
#          CLASIFICAR_MAX_TURNS (3), CLASIFICAR_MAX_BUDGET_USD (0.50), CLASIFICAR_MINIMO (0.75).
# Termina con código distinto de 0 si Claude falla, si la salida no es válida o si la
# exactitud no llega al mínimo (lo decide scripts/validar_clasificacion.py).
set -euo pipefail
cd "$(dirname "$0")/.."

SALIDA="${1:-clasificacion_resultado.json}"
MAX_TURNS="${CLASIFICAR_MAX_TURNS:-3}"
MAX_BUDGET_USD="${CLASIFICAR_MAX_BUDGET_USD:-0.50}"
MINIMO="${CLASIFICAR_MINIMO:-0.75}"
PY="${PYTHON:-python3}"
command -v "$PY" >/dev/null 2>&1 || PY=python

RESPUESTA="$(mktemp)"
trap 'rm -f "$RESPUESTA"' EXIT

# Las reglas (fuente única), las tareas y el esquema van en el propio mensaje:
# Claude no necesita herramientas, así que se le quitan todas las que escriben o salen a la red.
PROMPT="Clasifica TODAS las tareas siguientes aplicando únicamente estas reglas.

<reglas>
$(cat docs/REGLAS_CLASIFICACION.md)
</reglas>

<tareas>
$(cat data/tareas_demo.json)
</tareas>

Responde solo con el objeto JSON {\"tareas\": [...]} que pide el esquema, sin texto adicional."

echo "Clasificando con Claude (máx. ${MAX_TURNS} turnos, máx. US\$ ${MAX_BUDGET_USD})..." >&2
claude -p "$PROMPT" \
  --output-format json \
  --json-schema "$(cat scripts/clasificacion_schema.json)" \
  --max-turns "$MAX_TURNS" \
  --max-budget-usd "$MAX_BUDGET_USD" \
  --no-session-persistence \
  --disallowedTools Bash Edit Write NotebookEdit WebFetch WebSearch \
  < /dev/null > "$RESPUESTA"  # sin stdin: si no, claude espera 3 s por si llegan datos

# Extrae la salida estructurada (o, si no viene, el JSON del texto) y la guarda en $SALIDA.
"$PY" - "$RESPUESTA" "$SALIDA" <<'PYEOF'
import json
import re
import sys

respuesta = json.load(open(sys.argv[1], encoding="utf-8"))
if respuesta.get("is_error"):
    sys.exit(f"Claude terminó con error: {respuesta.get('subtype') or respuesta.get('result')}")
salida = respuesta.get("structured_output")
if salida is None:
    texto = re.sub(r"^```(?:json)?\s*|\s*```$", "", (respuesta.get("result") or "").strip())
    salida = json.loads(texto)
with open(sys.argv[2], "w", encoding="utf-8") as f:
    json.dump(salida, f, ensure_ascii=False, indent=2)
coste = respuesta.get("total_cost_usd")
print(f"Salida guardada en {sys.argv[2]}" + (f" (coste: US$ {coste:.4f})" if coste is not None else ""), file=sys.stderr)
PYEOF

"$PY" scripts/validar_clasificacion.py "$SALIDA" --minimo "$MINIMO"
