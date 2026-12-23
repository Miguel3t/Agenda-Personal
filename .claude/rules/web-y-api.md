---
paths:
  - "agenda_personal/web.py"
  - "web/**"
---

# Interfaz web y API

- El servidor escucha solo en `127.0.0.1`. No cambiar `HOST` ni añadir cabeceras CORS.
- Toda petición pasa por `_atender`: comprueba el `Host`, convierte errores en JSON y descarta el cuerpo no leído (en Windows, cerrar con datos sin leer corta la respuesta).
- Los `POST` y `PUT` leen el cuerpo con `_leer_cuerpo` (exige `application/json` y como máximo `MAX_CUERPO`). Nunca leer `rfile` directamente.
- `web.py` no contiene lógica de negocio: valida tipos de la entrada y llama a `tareas.py`, `gastos.py`, `ingresos.py`, `eventos.py` y `storage.py`. Un `ValueError` del dominio se responde como 400; "no encontrado" como 404; nunca se envía un traceback.
- En `web/index.html`, el texto se inserta siempre con `textContent` (nunca `innerHTML`) y los eventos con `addEventListener`: la CSP solo permite el script propio de la página por su hash.
- Las categorías y monedas se piden a `/api/categorias`; no repetirlas en el JavaScript.
- Cada ruta nueva lleva su prueba en `tests/test_web.py` (servidor en puerto 0 con carpeta temporal), incluidos los casos 400 y 404.
