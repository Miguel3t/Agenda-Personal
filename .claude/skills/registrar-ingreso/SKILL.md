---
name: registrar-ingreso
description: Registra un ingreso en la Agenda Personal con la propia aplicación (python -m agenda_personal ingreso), que valida el monto y lo guarda en céntimos. Úsala cuando pidan "/registrar-ingreso 1500 pago de proyecto", "anota un ingreso" o "registra que recibí X por Y".
argument-hint: <monto> <descripción>
allowed-tools: Bash(python -m agenda_personal ingreso *)
---

## Ingreso a registrar

Argumentos recibidos: `$ARGUMENTS`

## Instrucciones

1. Separa los argumentos: la **primera palabra** es el monto en soles (por ejemplo `1500.00`) y **todo lo demás** es la descripción.
   - Si falta el monto o la descripción, pide el dato que falta y no ejecutes nada.
   - No corrijas ni adivines el monto: pásalo tal cual lo escribió el usuario.
2. Si la descripción contiene alguno de estos caracteres: `'` `"` `` ` `` `$` `\` `;` `&` `|` `<` `>`, no ejecutes nada y pide que la escriban sin ellos.
3. Ejecuta **exactamente un comando**, con la descripción entre comillas simples para que llegue como un solo argumento:

   ```
   python -m agenda_personal ingreso <monto> '<descripción>'
   ```

   Ejemplo: `/registrar-ingreso 1500 pago de proyecto` →
   `python -m agenda_personal ingreso 1500 'pago de proyecto'`

   No añadas `--ingresos`, `--gastos`, `--datos` ni `--categoria`: la aplicación usa `data/ingresos.json` y la categoría `otros` por defecto. Los ingresos no se clasifican por palabras clave; el usuario puede cambiar la categoría después desde la interfaz web.
4. Nunca edites ni leas `data/ingresos.json` directamente, ni registres el ingreso por otra vía. La aplicación es la única que valida el monto y lo guarda en céntimos.

## Resultado

- **Si la aplicación lo acepta**, imprime una línea como `Ingreso #3: S/ 1500.00 (otros)`. Responde en una o dos líneas con el número del ingreso, el monto y la categoría.
- **Si la rechaza**, termina con código 1 e imprime `Error: ...`. Explica en español qué pasó y cómo corregirlo. Por ejemplo: el monto admite como máximo dos decimales; debe ser mayor que cero; supera el máximo permitido; no es un número. Después **detente**: no reintentes con otro monto, no cambies el formato del comando y no intentes guardarlo de otra forma. Que sea el usuario quien vuelva a ejecutar `/registrar-ingreso` con el dato corregido.
