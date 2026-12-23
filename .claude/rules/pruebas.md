---
paths:
  - "tests/**"
---

# Pruebas

- Solo biblioteca estándar (`unittest`). Se ejecutan con `python -m unittest discover -s tests` desde `agenda-personal-base/`.
- Sin red externa ni credenciales. Las pruebas de la web levantan el servidor en `127.0.0.1` con `puerto=0` y una carpeta temporal; nunca escriben en `data/`.
- Las funciones que dependen de la hora (`vencida`, `exportar_ics`...) se prueban pasando `ahora`, no con la hora real.
- Cada cambio de comportamiento lleva su prueba, incluido el caso inválido (400, `ValueError` o `ErrorDatos`) y que un error no deje datos a medias.
- Un fallo intermitente es un fallo: investigar la causa antes de reintentar.
