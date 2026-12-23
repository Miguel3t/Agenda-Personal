---
name: registrar-gasto
description: Registra un gasto en la Agenda Personal con la propia aplicación (python -m agenda_personal gasto), que valida el monto y lo guarda en céntimos. Úsala cuando pidan "/registrar-gasto 12.50 almuerzo", "anota un gasto" o "registra que gasté X en Y".
argument-hint: <monto> <descripción>
allowed-tools: Bash(python -m agenda_personal gasto *)
---

## Gasto a registrar

Argumentos recibidos: `$ARGUMENTS`

## Instrucciones

1. Separa los argumentos: la **primera palabra** es el monto en soles (por ejemplo `12.50`) y **todo lo demás** es la descripción.
   - Si falta el monto o la descripción, pide el dato que falta y no ejecutes nada.
   - No corrijas ni adivines el monto: pásalo tal cual lo escribió el usuario.
2. Si la descripción contiene alguno de estos caracteres: `'` `"` `` ` `` `$` `\` `;` `&` `|` `<` `>`, no ejecutes nada y pide que la escriban sin ellos.
3. Ejecuta **exactamente un comando**, con la descripción entre comillas simples para que llegue como un solo argumento:

   ```
   python -m agenda_personal gasto <monto> '<descripción>'
   ```

   Ejemplo: `/registrar-gasto 12.50 almuerzo en el mercado` →
   `python -m agenda_personal gasto 12.50 'almuerzo en el mercado'`

   No añadas `--gastos` ni `--datos`: la aplicación usa `data/gastos.json` por defecto.
4. Nunca edites ni leas `data/gastos.json` directamente, ni registres el gasto por otra vía. La aplicación es la única que valida el monto y lo guarda en céntimos.

## Resultado

- **Si la aplicación lo acepta**, imprime una línea como `Gasto #3: S/ 12.50 (comida)`. Responde en una o dos líneas con el número del gasto, el monto y la categoría asignada.
- **Si la rechaza**, termina con código 1 e imprime `Error: ...`. Explica en español qué pasó y cómo corregirlo. Por ejemplo: el monto admite como máximo dos decimales; debe ser mayor que cero; supera el máximo permitido; no es un número. Después **detente**: no reintentes con otro monto, no cambies el formato del comando y no intentes guardarlo de otra forma. Que sea el usuario quien vuelva a ejecutar `/registrar-gasto` con el dato corregido.
