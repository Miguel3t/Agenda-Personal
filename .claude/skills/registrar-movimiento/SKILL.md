---
name: registrar-movimiento
description: Registra un gasto o un ingreso en la Agenda Personal con la propia aplicación (python -m agenda_personal gasto / ingreso), que valida el monto y lo guarda en céntimos. Úsala cuando pidan "/registrar-movimiento gasto 12.50 almuerzo", "/registrar-movimiento ingreso 1500 pago de proyecto" o "anota un movimiento".
argument-hint: <gasto|ingreso> <monto> <descripción>
allowed-tools: Bash(python -m agenda_personal gasto *), Bash(python -m agenda_personal ingreso *)
---

## Movimiento a registrar

Argumentos recibidos: `$ARGUMENTS`

## Instrucciones

1. Separa los argumentos:
   - la **primera palabra** es el tipo: `gasto` o `ingreso` (sin distinguir mayúsculas);
   - la **segunda** es el monto en soles (por ejemplo `12.50`);
   - **todo lo demás** es la descripción.
   - Si el tipo no es `gasto` ni `ingreso`, o falta el monto o la descripción, pide el dato que falta y no ejecutes nada. No adivines el tipo a partir de la descripción.
   - No corrijas ni adivines el monto: pásalo tal cual lo escribió el usuario.
2. Si la descripción contiene alguno de estos caracteres: `'` `"` `` ` `` `$` `\` `;` `&` `|` `<` `>`, no ejecutes nada y pide que la escriban sin ellos.
3. Ejecuta **exactamente un comando**, con el tipo en minúsculas y la descripción entre comillas simples para que llegue como un solo argumento:

   ```
   python -m agenda_personal gasto <monto> '<descripción>'
   python -m agenda_personal ingreso <monto> '<descripción>'
   ```

   Ejemplos:
   - `/registrar-movimiento gasto 12.50 almuerzo en el mercado` → `python -m agenda_personal gasto 12.50 'almuerzo en el mercado'`
   - `/registrar-movimiento ingreso 1500 pago de proyecto` → `python -m agenda_personal ingreso 1500 'pago de proyecto'`

   No añadas `--gastos`, `--ingresos`, `--datos` ni `--categoria`: la aplicación usa `data/gastos.json` y `data/ingresos.json` por defecto. Los gastos se clasifican solos por palabras clave; los ingresos quedan en `otros` y la categoría se cambia después desde la interfaz web.
4. Nunca edites ni leas `data/gastos.json` ni `data/ingresos.json` directamente, ni registres el movimiento por otra vía. La aplicación es la única que valida el monto y lo guarda en céntimos.

## Resultado

- **Si la aplicación lo acepta**, imprime una línea como `Gasto #3: S/ 12.50 (comida)` o `Ingreso #2: S/ 1500.00 (otros)`. Responde en una o dos líneas con el tipo, el número, el monto y la categoría.
- **Si la rechaza**, termina con código 1 e imprime `Error: ...`. Explica en español qué pasó y cómo corregirlo. Por ejemplo: el monto admite como máximo dos decimales; debe ser mayor que cero; supera el máximo permitido; no es un número. Después **detente**: no reintentes con otro monto, no cambies el tipo ni el formato del comando y no intentes guardarlo de otra forma. Que sea el usuario quien vuelva a ejecutar `/registrar-movimiento` con el dato corregido.
