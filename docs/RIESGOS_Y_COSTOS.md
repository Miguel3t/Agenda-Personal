# Riesgos y costos

## Costos

| Elemento | Costo | Cómo se controla |
|---|---|---|
| Aplicación (CLI y web) | Ninguno: es local y sin servicios externos | — |
| Pruebas y `verificar_entrega.py` | Ninguno: sin red ni credenciales | Se ejecutan en cada push en GitHub Actions (minutos gratuitos en repositorios públicos) |
| `scripts/clasificar.sh` | Consume la API de Anthropic. Una ejecución real (12 tareas) costó **US$ 0.31**. | Tope por ejecución `--max-budget-usd` (0.50 por defecto, `CLASIFICAR_MAX_BUDGET_USD`) y `--max-turns` 3. Claude no tiene herramientas, así que no da vueltas. |
| Workflow `clasificacion.yml` | El mismo de cada ejecución | Solo manual (`workflow_dispatch`), con un tope de gasto en el formulario, sin ejecuciones simultáneas y con un límite de 10 minutos |
| Servidor MCP de GitHub (`.mcp.json`) | Sin costo directo. Usa un token personal. | Token por `${GITHUB_MCP_TOKEN}`, nunca escrito en el repositorio |

**Estimación:** clasificar una vez por semana ronda US$ 1.30 al mes. El costo crece con el número de tareas, porque todas van en el mensaje.

## Riesgos

| Riesgo | Probabilidad | Impacto | Mitigación |
|---|---|---|---|
| Filtrar un secreto (`.env`, token de GitHub, clave de la API) | Media | Alto | `.env` en `.gitignore`; `deny` en `settings.json` y hook `guard.py` impiden leerlo o editarlo; `.mcp.json` con `${VARIABLE}`; el workflow busca patrones de claves; la clave de Anthropic solo como secreto de GitHub |
| Otra web llama a la API local (DNS rebinding o CSRF) | Baja | Medio | Solo `127.0.0.1`, comprobación del `Host`, `application/json` obligatorio, sin CORS |
| Inyección de HTML o JS por títulos o notas | Baja | Medio | La página usa `textContent` y una CSP con el hash del script; los textos se limpian de caracteres de control e invisibles |
| Datos corruptos o editados a mano | Media | Medio | Validación estricta al cargar, con un mensaje claro y sin traceback; escritura atómica que no deja archivos a medias |
| Un cliente lento bloquea el servidor de un solo hilo | Baja | Bajo | Tiempo máximo de 10 s por conexión y descarte acotado del cuerpo |
| La clasificación de Claude baja de calidad o cambia el modelo | Media | Bajo | Salida forzada al esquema; `validar_clasificacion.py` falla si la exactitud baja del 75 % o falta alguna tarea |
| Gasto descontrolado de la API | Baja | Medio | Topes por ejecución, workflow solo manual, `ask` para `clasificar.sh` y `claude` en `settings.json` |
| Un agente ejecuta comandos destructivos | Baja | Alto | `deny` y `guard.py` bloquean `rm -rf`, `Remove-Item -Recurse -Force`, `git push --force`, `git reset --hard` y descargar para ejecutar |
| Confundir los datos ficticios con reales | Baja | Medio | El proyecto usa solo datos ficticios y no se conecta a cuentas reales (ver `docs/DECISIONES.md`, punto 1) |

## Riesgos aceptados
- **Ids reutilizados:** si se elimina el elemento más reciente, el siguiente recibe su número. Nada guarda referencias a elementos borrados.
- **Subcadenas:** la clasificación por palabras clave compara subcadenas. Es un defecto sembrado del curso.
- **Sin sincronización externa:** no hay copia de seguridad automática de `data/`.
