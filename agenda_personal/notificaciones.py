"""Recordatorios simulados (no envía correos reales)."""
import logging

from . import config
from .tareas import Tarea

registro = logging.getLogger(__name__)


def notificar(tarea: Tarea) -> bool:
    """Simula el envío de un recordatorio. Devuelve True si 'se envió'."""
    try:
        print(
            f"[recordatorio] #{tarea.id} {tarea.titulo} "
            f"({tarea.prioridad}) vía {config.SMTP_HOST}"
        )
        return True
    except (OSError, UnicodeError) as e:
        # Un fallo del recordatorio no impide guardar la tarea, pero queda registrado.
        registro.warning("No se pudo enviar el recordatorio de la tarea #%s: %s", tarea.id, e)
    return False
