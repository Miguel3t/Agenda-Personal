"""Interfaz web local de la agenda personal (solo biblioteca estándar).

Se inicia con ``python -m agenda_personal.web`` desde la carpeta del proyecto y
escucha solo en 127.0.0.1:8000. La lógica de negocio está en tareas.py, gastos.py
y storage.py; este módulo solo traduce HTTP/JSON a esas funciones.
"""
from __future__ import annotations

import base64
import hashlib
import json
import re
import sys
from dataclasses import asdict
from datetime import date, datetime, timedelta
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from . import storage
from .gastos import (
    CATEGORIAS_GASTO,
    MONEDAS,
    MovimientoNoEncontrado,
    buscar_movimiento,
    editar_gasto,
    formato_dolares,
    formato_soles,
    formato_tipo_cambio,
    registrar_gasto,
    resumen_por_categoria,
)
from .eventos import (
    FORMATO_FECHA_HORA,
    EventoNoEncontrado,
    buscar_evento,
    cancelar_evento,
    crear_evento,
    editar_evento,
    reactivar_evento,
)
from .ingresos import CATEGORIAS_INGRESO, editar_ingreso, registrar_ingreso
from .tareas import (
    TareaNoEncontrada,
    buscar_tarea,
    completar_tarea,
    crear_tarea,
    editar_tarea,
    validar_padre,
    vencida,
)

HOST = "127.0.0.1"
PUERTO = 8000
MAX_CUERPO = 64 * 1024
MAX_DESCARTE = 1024 * 1024  # lo máximo que se lee para descartar un cuerpo no usado antes de cerrar
PAGINA = Path(__file__).resolve().parent.parent / "web" / "index.html"
# Lo escribe la skill /resumen-semanal; la web solo lo lee. Relativo al directorio actual, como data/.
RUTA_RESUMEN_SEMANAL = Path("docs/resumen_semanal.md")
MAX_RESUMEN_SEMANAL = 64 * 1024

DIAS_PROXIMOS = 7  # el resumen lista las tareas que vencen en esta ventana

_RUTA_COMPLETAR = re.compile(r"^/api/tareas/(\d{1,9})/completar$")
_RUTA_TAREA = re.compile(r"^/api/tareas/(\d{1,9})$")
_RUTA_MOVIMIENTOS = re.compile(r"^/api/(gastos|ingresos)$")
_RUTA_MOVIMIENTO = re.compile(r"^/api/(gastos|ingresos)/(\d{1,9})$")
_RUTA_EVENTO = re.compile(r"^/api/eventos/(\d{1,9})$")
_RUTA_ESTADO_EVENTO = re.compile(r"^/api/eventos/(\d{1,9})/(cancelar|reactivar)$")
_MES = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")
_SCRIPT = re.compile(r"<script>(.*?)</script>", re.DOTALL)

# Lo que cambia entre gastos e ingresos; el resto de la API es común.
# registrar(id, datos) y editar(item, datos) reciben los campos ya leídos del cuerpo.
_MOVIMIENTOS = {
    "gastos": {
        "nombre": "gasto", "ruta": "ruta_gastos",
        "cargar": storage.cargar_gastos, "guardar": storage.guardar_gastos,
        "registrar": lambda i, d: registrar_gasto(i, d["monto"], d["nota"], d["fecha"], d["moneda"],
                                                  d["tipo_cambio"], d["categoria"]),
        "editar": lambda m, d: editar_gasto(m, d["monto"], d["nota"], d["fecha"], d["moneda"],
                                            d["tipo_cambio"], d["categoria"]),
    },
    "ingresos": {
        "nombre": "ingreso", "ruta": "ruta_ingresos",
        "cargar": storage.cargar_ingresos, "guardar": storage.guardar_ingresos,
        "registrar": lambda i, d: registrar_ingreso(i, d["monto"], d["categoria"], d["nota"], d["fecha"],
                                                    d["moneda"], d["tipo_cambio"]),
        "editar": lambda m, d: editar_ingreso(m, d["monto"], d["categoria"], d["nota"], d["fecha"],
                                              d["moneda"], d["tipo_cambio"]),
    },
}


class ErrorPeticion(Exception):
    """Error que se responde al cliente con su código y un mensaje claro."""

    def __init__(self, estado: HTTPStatus, mensaje: str):
        super().__init__(mensaje)
        self.estado = estado
        self.mensaje = mensaje


def _texto(cuerpo: dict, campo: str, obligatorio: bool = False):
    """Devuelve el campo si es texto (o None si falta y no es obligatorio)."""
    valor = cuerpo.get(campo)
    if valor is None or valor == "":
        if obligatorio:
            raise ErrorPeticion(HTTPStatus.BAD_REQUEST, f"Falta el campo '{campo}'.")
        return None
    if not isinstance(valor, str):
        raise ErrorPeticion(HTTPStatus.BAD_REQUEST, f"El campo '{campo}' debe ser texto.")
    return valor


def _tarea_json(t) -> dict:
    return {**asdict(t), "vencida": vencida(t)}


def _numero(cuerpo: dict, campo: str, obligatorio: bool = False):
    """Un número escrito por el usuario: se acepta como texto o como número JSON (nunca booleano)."""
    valor = cuerpo.get(campo)
    if valor is None or valor == "":
        if obligatorio:
            raise ErrorPeticion(HTTPStatus.BAD_REQUEST, f"El campo '{campo}' es obligatorio y debe ser un número.")
        return None
    if isinstance(valor, bool) or not isinstance(valor, (str, int, float)):
        raise ErrorPeticion(HTTPStatus.BAD_REQUEST, f"El campo '{campo}' debe ser un número.")
    return str(valor)


def _datos_movimiento(cuerpo: dict) -> dict:
    return {
        "monto": _numero(cuerpo, "monto", obligatorio=True),
        "moneda": _texto(cuerpo, "moneda") or "PEN",
        "tipo_cambio": _numero(cuerpo, "tipo_cambio"),
        "nota": _texto(cuerpo, "nota") or "",
        "fecha": _texto(cuerpo, "fecha"),
        "categoria": _texto(cuerpo, "categoria"),
    }


def _movimiento_json(m, nombre: str = "gasto") -> dict:
    datos = {**asdict(m), "tipo": nombre, "soles": formato_soles(m.monto_centimos)}
    if m.moneda == "USD":
        datos["original"] = formato_dolares(m.monto_original_centimos)
        datos["tipo_cambio_texto"] = formato_tipo_cambio(m.tipo_cambio)
    return datos


def _evento_json(e) -> dict:
    return {**asdict(e), "pasado": e.fin < datetime.now().strftime(FORMATO_FECHA_HORA)}


def _por_categoria(items, hoy: date) -> tuple[list[dict], int]:
    por_cat = resumen_por_categoria(items, hoy.year, hoy.month)
    filas = [{"categoria": c, "centimos": v, "soles": formato_soles(v)} for c, v in sorted(por_cat.items())]
    return filas, sum(por_cat.values())


class ManejadorAgenda(BaseHTTPRequestHandler):
    server_version = "AgendaPersonal"
    sys_version = ""
    # El servidor es de un solo hilo: un cliente lento no debe poder bloquearlo indefinidamente.
    timeout = 10

    # --- Respuestas -------------------------------------------------------
    def _cabeceras_comunes(self, tipo: str, largo: int) -> None:
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(largo))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cache-Control", "no-store")

    def _json(self, estado: HTTPStatus, datos) -> None:
        cuerpo = json.dumps(datos, ensure_ascii=False).encode("utf-8")
        self.send_response(estado)
        self._cabeceras_comunes("application/json; charset=utf-8", len(cuerpo))
        self.end_headers()
        self.wfile.write(cuerpo)

    def _pagina(self) -> None:
        html = PAGINA.read_text(encoding="utf-8")
        # Solo se permite ejecutar el script propio de la página (por su hash).
        hashes = " ".join(
            "'sha256-" + base64.b64encode(hashlib.sha256(s.encode("utf-8")).digest()).decode() + "'"
            for s in _SCRIPT.findall(html)
        )
        hashes = hashes or "'none'"
        cuerpo = html.encode("utf-8")
        self.send_response(HTTPStatus.OK)
        self._cabeceras_comunes("text/html; charset=utf-8", len(cuerpo))
        self.send_header(
            "Content-Security-Policy",
            f"default-src 'none'; script-src {hashes}; "
            "style-src 'unsafe-inline'; connect-src 'self'; form-action 'none'; "
            "frame-ancestors 'none'; base-uri 'none'",
        )
        self.end_headers()
        self.wfile.write(cuerpo)

    # --- Entrada ----------------------------------------------------------
    def _comprobar_host(self) -> None:
        """Evita el DNS rebinding: solo se aceptan los nombres locales del servidor."""
        puerto = self.server.server_address[1]
        permitidos = {f"127.0.0.1:{puerto}", f"localhost:{puerto}"}
        if (self.headers.get("Host") or "").lower() not in permitidos:
            raise ErrorPeticion(HTTPStatus.FORBIDDEN, "Host no permitido.")

    def _leer_cuerpo(self) -> dict:
        tipo = (self.headers.get("Content-Type") or "").split(";")[0].strip().lower()
        if tipo != "application/json":
            raise ErrorPeticion(HTTPStatus.UNSUPPORTED_MEDIA_TYPE,
                                "El cuerpo debe enviarse como application/json.")
        try:
            largo = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            raise ErrorPeticion(HTTPStatus.BAD_REQUEST, "Content-Length inválido.") from None
        if largo < 0:
            raise ErrorPeticion(HTTPStatus.BAD_REQUEST, "Content-Length inválido.")
        if largo > MAX_CUERPO:
            self.close_connection = True
            raise ErrorPeticion(HTTPStatus.REQUEST_ENTITY_TOO_LARGE,
                                f"El cuerpo supera el máximo de {MAX_CUERPO} bytes.")
        datos = self.rfile.read(largo) if largo else b""
        self._cuerpo_leido = True
        try:
            cuerpo = json.loads(datos.decode("utf-8")) if largo else {}
        except (UnicodeDecodeError, json.JSONDecodeError, RecursionError):
            raise ErrorPeticion(HTTPStatus.BAD_REQUEST, "El cuerpo no es un JSON válido.") from None
        if not isinstance(cuerpo, dict):
            raise ErrorPeticion(HTTPStatus.BAD_REQUEST, "El cuerpo debe ser un objeto JSON.")
        return cuerpo

    def _descartar_cuerpo(self) -> None:
        """Lee y descarta el cuerpo que la petición no llegó a usar (p. ej. al responder 404 o 413).

        Si se cierra el socket con datos sin leer, Windows corta la conexión con un reinicio
        y el cliente pierde la respuesta que ya se le había enviado."""
        if self._cuerpo_leido:
            return
        try:
            largo = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            largo = 0
        if largo <= 0:
            return
        self.close_connection = True
        restante = min(largo, MAX_DESCARTE)
        try:
            self.connection.settimeout(0.5)  # solo lo que ya llegó: no se espera a un cliente que mintió
            while restante > 0:
                trozo = self.rfile.read1(min(restante, 64 * 1024))
                if not trozo:
                    break
                restante -= len(trozo)
        except OSError:  # incluye el tiempo agotado
            pass

    # --- Despacho ---------------------------------------------------------
    def _atender(self, metodo: str) -> None:
        self._cuerpo_leido = False
        try:
            self._comprobar_host()
            ruta = urlsplit(self.path).path
            {"GET": self._get, "POST": self._post, "PUT": self._put, "DELETE": self._delete}[metodo](ruta)
        except ErrorPeticion as e:
            self._json(e.estado, {"error": e.mensaje})
        except storage.ErrorDatos as e:
            self._json(HTTPStatus.INTERNAL_SERVER_ERROR,
                       {"error": f"Los datos guardados no tienen el formato esperado: {e}"})
        except Exception:  # noqa: BLE001 - nunca se envía el traceback al cliente
            self.log_error("Error inesperado en %s %s", metodo, self.path)
            self._json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": "Error interno del servidor."})
        finally:
            self._descartar_cuerpo()

    def do_GET(self) -> None:  # noqa: N802 - nombre exigido por http.server
        self._atender("GET")

    def do_POST(self) -> None:  # noqa: N802
        self._atender("POST")

    def do_PUT(self) -> None:  # noqa: N802
        self._atender("PUT")

    def do_DELETE(self) -> None:  # noqa: N802
        self._atender("DELETE")

    def _get(self, ruta: str) -> None:
        srv = self.server
        movimientos = _RUTA_MOVIMIENTOS.match(ruta)
        if ruta in ("/", "/index.html"):
            self._pagina()
        elif ruta == "/api/tareas":
            self._json(HTTPStatus.OK, [_tarea_json(t) for t in storage.cargar(srv.ruta_tareas)])
        elif movimientos:
            self._listar_movimientos(movimientos.group(1))
        elif ruta == "/api/eventos":
            self._listar_eventos()
        elif ruta == "/api/categorias":
            self._json(HTTPStatus.OK, {"gasto": [*CATEGORIAS_GASTO, "otros"],
                                       "ingreso": list(CATEGORIAS_INGRESO), "monedas": list(MONEDAS)})
        elif ruta == "/api/resumen":
            self._json(HTTPStatus.OK, self._resumen())
        elif ruta == "/api/resumen-semanal":
            self._json(HTTPStatus.OK, self._resumen_semanal())
        else:
            raise ErrorPeticion(HTTPStatus.NOT_FOUND, "Ruta no encontrada.")

    def _resumen_semanal(self) -> dict:
        """Devuelve como texto el Markdown que genera la skill /resumen-semanal (solo lectura)."""
        ruta = self.server.ruta_resumen_semanal
        try:
            with open(ruta, "rb") as f:
                datos = f.read(MAX_RESUMEN_SEMANAL + 1)
            modificado = datetime.fromtimestamp(ruta.stat().st_mtime)
        except FileNotFoundError:
            raise ErrorPeticion(HTTPStatus.NOT_FOUND,
                                "Aún no hay resumen semanal: genéralo con /resumen-semanal.") from None
        if len(datos) > MAX_RESUMEN_SEMANAL:
            raise ErrorPeticion(HTTPStatus.INTERNAL_SERVER_ERROR,
                                f"El resumen semanal supera el máximo de {MAX_RESUMEN_SEMANAL} bytes.")
        try:
            texto = datos.decode("utf-8")
        except UnicodeDecodeError:
            raise ErrorPeticion(HTTPStatus.INTERNAL_SERVER_ERROR,
                                "El resumen semanal no está en UTF-8.") from None
        return {"contenido": texto, "actualizado": modificado.isoformat(timespec="minutes")}

    # --- Gastos e ingresos ------------------------------------------------
    def _coleccion(self, clave: str):
        conf = _MOVIMIENTOS[clave]
        ruta = getattr(self.server, conf["ruta"])
        return conf, conf["cargar"](ruta), ruta

    def _listar_movimientos(self, clave: str) -> None:
        mes = parse_qs(urlsplit(self.path).query).get("mes", [None])[0]
        if mes is not None and not _MES.match(mes):
            raise ErrorPeticion(HTTPStatus.BAD_REQUEST, f"El mes debe tener el formato AAAA-MM: {mes[:20]!r}")
        conf, items, _ = self._coleccion(clave)
        if mes:
            items = [m for m in items if m.fecha.startswith(mes)]
        items = sorted(items, key=lambda m: (m.fecha, m.id), reverse=True)
        self._json(HTTPStatus.OK, [_movimiento_json(m, conf["nombre"]) for m in items])

    def _crear_movimiento(self, clave: str) -> None:
        datos = _datos_movimiento(self._leer_cuerpo())
        conf, items, ruta = self._coleccion(clave)
        try:
            m = conf["registrar"](storage.siguiente_id(items), datos)
        except ValueError as e:
            raise ErrorPeticion(HTTPStatus.BAD_REQUEST, str(e)) from None
        items.append(m)
        conf["guardar"](items, ruta)
        self._json(HTTPStatus.CREATED, _movimiento_json(m, conf["nombre"]))

    def _buscar_movimiento(self, clave: str, item_id: int):
        conf, items, ruta = self._coleccion(clave)
        try:
            return conf, items, ruta, buscar_movimiento(items, item_id, conf["nombre"])
        except MovimientoNoEncontrado as e:
            raise ErrorPeticion(HTTPStatus.NOT_FOUND, str(e)) from None

    def _editar_movimiento(self, clave: str, item_id: int) -> None:
        datos = _datos_movimiento(self._leer_cuerpo())
        conf, items, ruta, m = self._buscar_movimiento(clave, item_id)
        try:
            conf["editar"](m, datos)
        except ValueError as e:
            raise ErrorPeticion(HTTPStatus.BAD_REQUEST, str(e)) from None
        conf["guardar"](items, ruta)
        self._json(HTTPStatus.OK, _movimiento_json(m, conf["nombre"]))

    def _eliminar_movimiento(self, clave: str, item_id: int) -> None:
        conf, items, ruta, m = self._buscar_movimiento(clave, item_id)
        items.remove(m)
        conf["guardar"](items, ruta)
        self._json(HTTPStatus.OK, {"eliminado": m.id, "tipo": conf["nombre"]})

    def _delete(self, ruta: str) -> None:
        movimiento = _RUTA_MOVIMIENTO.match(ruta)
        evento = _RUTA_EVENTO.match(ruta)
        if movimiento:
            self._eliminar_movimiento(movimiento.group(1), int(movimiento.group(2)))
        elif evento:
            self._eliminar_evento(int(evento.group(1)))
        else:
            raise ErrorPeticion(HTTPStatus.NOT_FOUND, "Ruta no encontrada.")

    # --- Eventos ----------------------------------------------------------
    def _datos_evento(self) -> dict:
        cuerpo = self._leer_cuerpo()
        return {
            "titulo": _texto(cuerpo, "titulo", obligatorio=True),
            "inicio": _texto(cuerpo, "inicio", obligatorio=True),
            "fin": _texto(cuerpo, "fin", obligatorio=True),
            "lugar": _texto(cuerpo, "lugar") or "",
            "descripcion": _texto(cuerpo, "descripcion") or "",
            "invitados": cuerpo.get("invitados"),
        }

    def _buscar_evento(self, evento_id: int):
        eventos = storage.cargar_eventos(self.server.ruta_eventos)
        try:
            return eventos, buscar_evento(eventos, evento_id)
        except EventoNoEncontrado as e:
            raise ErrorPeticion(HTTPStatus.NOT_FOUND, str(e)) from None

    def _guardar_evento(self, eventos, evento, estado=HTTPStatus.OK) -> None:
        storage.guardar_eventos(eventos, self.server.ruta_eventos)
        self._json(estado, _evento_json(evento))

    def _listar_eventos(self) -> None:
        eventos = sorted(storage.cargar_eventos(self.server.ruta_eventos), key=lambda e: (e.inicio, e.id))
        self._json(HTTPStatus.OK, [_evento_json(e) for e in eventos])

    def _crear_evento(self) -> None:
        datos = self._datos_evento()
        eventos = storage.cargar_eventos(self.server.ruta_eventos)
        try:
            e = crear_evento(storage.siguiente_id(eventos), **datos)
        except ValueError as error:
            raise ErrorPeticion(HTTPStatus.BAD_REQUEST, str(error)) from None
        eventos.append(e)
        self._guardar_evento(eventos, e, HTTPStatus.CREATED)

    def _editar_evento(self, evento_id: int) -> None:
        datos = self._datos_evento()
        eventos, e = self._buscar_evento(evento_id)
        try:
            editar_evento(e, **datos)
        except ValueError as error:
            raise ErrorPeticion(HTTPStatus.BAD_REQUEST, str(error)) from None
        self._guardar_evento(eventos, e)

    def _cambiar_estado_evento(self, evento_id: int, accion: str) -> None:
        self._leer_cuerpo()
        eventos, e = self._buscar_evento(evento_id)
        try:
            (cancelar_evento if accion == "cancelar" else reactivar_evento)(e)
        except ValueError as error:
            raise ErrorPeticion(HTTPStatus.BAD_REQUEST, str(error)) from None
        self._guardar_evento(eventos, e)

    def _eliminar_evento(self, evento_id: int) -> None:
        eventos, e = self._buscar_evento(evento_id)
        eventos.remove(e)
        storage.guardar_eventos(eventos, self.server.ruta_eventos)
        self._json(HTTPStatus.OK, {"eliminado": e.id, "tipo": "evento"})

    def _post(self, ruta: str) -> None:
        srv = self.server
        completar = _RUTA_COMPLETAR.match(ruta)
        if ruta == "/api/tareas":
            cuerpo = self._leer_cuerpo()
            tareas = storage.cargar(srv.ruta_tareas)
            try:
                t = crear_tarea(
                    storage.siguiente_id(tareas),
                    _texto(cuerpo, "titulo", obligatorio=True),
                    _texto(cuerpo, "descripcion") or "",
                    _texto(cuerpo, "proyecto") or "personal",
                    _texto(cuerpo, "fecha_limite"),
                    validar_padre(tareas, cuerpo.get("padre_id")),
                )
            except ValueError as e:
                raise ErrorPeticion(HTTPStatus.BAD_REQUEST, str(e)) from None
            tareas.append(t)
            storage.guardar(tareas, srv.ruta_tareas)
            self._json(HTTPStatus.CREATED, _tarea_json(t))
        elif completar:
            self._leer_cuerpo()
            tarea_id = int(completar.group(1))
            tareas = storage.cargar(srv.ruta_tareas)
            try:
                t = completar_tarea(tareas, tarea_id)
            except TareaNoEncontrada as e:
                raise ErrorPeticion(HTTPStatus.NOT_FOUND, str(e)) from None
            except ValueError as e:  # p. ej. subtareas pendientes
                raise ErrorPeticion(HTTPStatus.BAD_REQUEST, str(e)) from None
            storage.guardar(tareas, srv.ruta_tareas)
            self._json(HTTPStatus.OK, _tarea_json(t))
        elif _RUTA_MOVIMIENTOS.match(ruta):
            self._crear_movimiento(_RUTA_MOVIMIENTOS.match(ruta).group(1))
        elif ruta == "/api/eventos":
            self._crear_evento()
        elif _RUTA_ESTADO_EVENTO.match(ruta):
            evento = _RUTA_ESTADO_EVENTO.match(ruta)
            self._cambiar_estado_evento(int(evento.group(1)), evento.group(2))
        else:
            raise ErrorPeticion(HTTPStatus.NOT_FOUND, "Ruta no encontrada.")

    def _put(self, ruta: str) -> None:
        srv = self.server
        tarea = _RUTA_TAREA.match(ruta)
        if tarea:
            cuerpo = self._leer_cuerpo()
            tareas = storage.cargar(srv.ruta_tareas)
            try:
                t = buscar_tarea(tareas, int(tarea.group(1)))
            except TareaNoEncontrada as e:
                raise ErrorPeticion(HTTPStatus.NOT_FOUND, str(e)) from None
            try:
                editar_tarea(
                    t,
                    _texto(cuerpo, "titulo", obligatorio=True),
                    _texto(cuerpo, "descripcion") or "",
                    _texto(cuerpo, "fecha_limite"),
                )
            except ValueError as e:
                raise ErrorPeticion(HTTPStatus.BAD_REQUEST, str(e)) from None
            storage.guardar(tareas, srv.ruta_tareas)
            self._json(HTTPStatus.OK, _tarea_json(t))
        elif _RUTA_MOVIMIENTO.match(ruta):
            movimiento = _RUTA_MOVIMIENTO.match(ruta)
            self._editar_movimiento(movimiento.group(1), int(movimiento.group(2)))
        elif _RUTA_EVENTO.match(ruta):
            self._editar_evento(int(_RUTA_EVENTO.match(ruta).group(1)))
        else:
            raise ErrorPeticion(HTTPStatus.NOT_FOUND, "Ruta no encontrada.")

    def _resumen(self) -> dict:
        """Dos bloques separados: el dinero del mes y la calendarización."""
        srv = self.server
        hoy = date.today()
        gastos_cat, gastos = _por_categoria(storage.cargar_gastos(srv.ruta_gastos), hoy)
        ingresos_cat, ingresos = _por_categoria(storage.cargar_ingresos(srv.ruta_ingresos), hoy)
        pendientes = [t for t in storage.cargar(srv.ruta_tareas) if t.estado != "hecha"]
        limite = (hoy + timedelta(days=DIAS_PROXIMOS)).isoformat()
        proximas = sorted(
            (t for t in pendientes if t.fecha_limite and hoy.isoformat() <= t.fecha_limite <= limite),
            key=lambda t: (t.fecha_limite, t.id),
        )
        mes = f"{hoy.year:04d}-{hoy.month:02d}"
        eventos = storage.cargar_eventos(srv.ruta_eventos)
        ahora = datetime.now().strftime(FORMATO_FECHA_HORA)
        hasta = (datetime.now() + timedelta(days=DIAS_PROXIMOS)).strftime(FORMATO_FECHA_HORA)
        # Próximos: confirmados que aún no terminaron y empiezan dentro de la ventana (incluye los que están en curso).
        eventos_proximos = sorted(
            (e for e in eventos if e.estado == "confirmado" and e.fin >= ahora and e.inicio <= hasta),
            key=lambda e: (e.inicio, e.id),
        )
        del_mes = [e for e in eventos if e.inicio.startswith(mes)]
        return {
            "mes": mes,
            "finanzas": {
                "ingresos_por_categoria": ingresos_cat,
                "ingresos_centimos": ingresos,
                "ingresos_soles": formato_soles(ingresos),
                "gastos_por_categoria": gastos_cat,
                "gastos_centimos": gastos,
                "gastos_soles": formato_soles(gastos),
                "saldo_centimos": ingresos - gastos,
                "saldo_soles": formato_soles(ingresos - gastos),
            },
            "calendarizacion": {
                "tareas_pendientes": len(pendientes),
                "tareas_vencidas": sum(1 for t in pendientes if vencida(t)),
                "dias_proximos": DIAS_PROXIMOS,
                "tareas_proximas": [
                    {"id": t.id, "titulo": t.titulo, "fecha_limite": t.fecha_limite} for t in proximas
                ],
                "eventos_mes": sum(1 for e in del_mes if e.estado == "confirmado"),
                "eventos_cancelados_mes": sum(1 for e in del_mes if e.estado == "cancelado"),
                "eventos_proximos": [
                    {"id": e.id, "titulo": e.titulo, "inicio": e.inicio, "fin": e.fin, "lugar": e.lugar}
                    for e in eventos_proximos
                ],
            },
        }

    def log_message(self, formato, *args) -> None:
        if self.server.registrar:
            super().log_message(formato, *args)


class ServidorAgenda(HTTPServer):
    """Servidor de un solo hilo: cada petición lee y reescribe el JSON sin competir con otra."""

    def __init__(self, direccion, ruta_tareas, ruta_gastos, registrar: bool = True,
                 ruta_ingresos=None, ruta_eventos=None, ruta_resumen_semanal=RUTA_RESUMEN_SEMANAL):
        self.ruta_tareas = Path(ruta_tareas)
        self.ruta_resumen_semanal = Path(ruta_resumen_semanal)
        self.ruta_gastos = Path(ruta_gastos)
        # Por defecto, los ingresos van junto a los gastos y los eventos junto a las tareas (data/).
        self.ruta_ingresos = Path(ruta_ingresos) if ruta_ingresos else self.ruta_gastos.with_name("ingresos.json")
        self.ruta_eventos = Path(ruta_eventos) if ruta_eventos else self.ruta_tareas.with_name("eventos.json")
        self.registrar = registrar
        super().__init__(direccion, ManejadorAgenda)


def crear_servidor(ruta_tareas=storage.RUTA_DEFECTO, ruta_gastos=storage.RUTA_GASTOS,
                   puerto: int = PUERTO, registrar: bool = True, ruta_ingresos=None,
                   ruta_eventos=None, ruta_resumen_semanal=RUTA_RESUMEN_SEMANAL) -> ServidorAgenda:
    """Crea el servidor escuchando solo en 127.0.0.1 (puerto 0 = uno libre, para las pruebas)."""
    return ServidorAgenda((HOST, puerto), ruta_tareas, ruta_gastos, registrar, ruta_ingresos, ruta_eventos,
                          ruta_resumen_semanal)


def main() -> int:
    servidor = crear_servidor()
    print(f"Agenda Personal en http://{HOST}:{servidor.server_address[1]}/ (Ctrl+C para salir)")
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        print("\nServidor detenido.", file=sys.stderr)
    finally:
        servidor.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
