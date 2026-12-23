"""Configuración de la aplicación.

Los secretos nunca se escriben en el código: se leen de variables de entorno
(definidas en .env, que no se versiona; los nombres están en .env.example).
"""
import os

SMTP_HOST = os.getenv("SMTP_HOST", "smtp.ejemplo.local")
