"""Pruebas de la API de la interfaz web local (sin red externa: solo 127.0.0.1)."""
import http.client
import json
import re
import tempfile
import threading
import unittest
from datetime import date, timedelta
from pathlib import Path

from agenda_personal import web


class BaseWeb(unittest.TestCase):
    def setUp(self):
        self._temporal = tempfile.TemporaryDirectory()
        carpeta = Path(self._temporal.name)
        self.ruta_tareas = carpeta / "tareas.json"
        self.ruta_gastos = carpeta / "gastos.json"
        self.ruta_semanal = carpeta / "resumen_semanal.md"
        self.servidor = web.crear_servidor(self.ruta_tareas, self.ruta_gastos, puerto=0, registrar=False,
                                           ruta_resumen_semanal=self.ruta_semanal)
        self.puerto = self.servidor.server_address[1]
        # Sondeo corto: shutdown() espera hasta un intervalo completo (0,5 s por defecto).
        self.hilo = threading.Thread(target=self.servidor.serve_forever, kwargs={"poll_interval": 0.01},
                                     daemon=True)
        self.hilo.start()

    def tearDown(self):
        self.servidor.shutdown()
        self.servidor.server_close()
        self.hilo.join(timeout=5)
        self._temporal.cleanup()

    def pedir(self, metodo, ruta, cuerpo=None, cabeceras=None, crudo=None):
        """Devuelve (estado, datos, cabeceras). Si 'cuerpo' se da, se envía como JSON."""
        conexion = http.client.HTTPConnection("127.0.0.1", self.puerto, timeout=5)
        cab = dict(cabeceras or {})
        datos = crudo
        if cuerpo is not None:
            datos = json.dumps(cuerpo).encode("utf-8")
            cab.setdefault("Content-Type", "application/json")
        try:
            conexion.request(metodo, ruta, body=datos, headers=cab)
            resp = conexion.getresponse()
            texto = resp.read().decode("utf-8")
            tipo = resp.getheader("Content-Type", "")
            valor = json.loads(texto) if tipo.startswith("application/json") else texto
            return resp.status, valor, resp
        finally:
            conexion.close()


class TestServidor(BaseWeb):
    def test_escucha_solo_en_localhost(self):
        self.assertEqual(web.HOST, "127.0.0.1")
        self.assertEqual(web.PUERTO, 8000)
        self.assertEqual(self.servidor.server_address[0], "127.0.0.1")

    def test_pagina_con_panel_agentes(self):
        estado, html, resp = self.pedir("GET", "/")
        self.assertEqual(estado, 200)
        self.assertIn("Nueva tarea", html)
        self.assertIn("Nuevo movimiento", html)
        self.assertIn("Agentes", html)
        self.assertIn("Disponible en la Sesión 6", html)
        self.assertIn("<h2>Finanzas</h2>", html)
        self.assertIn("<h2>Calendarización</h2>", html)
        script_src = resp.getheader("Content-Security-Policy").split("script-src")[1].split(";")[0]
        self.assertIn("'sha256-", script_src)
        self.assertNotIn("unsafe-inline", script_src)

    def test_ruta_desconocida_404(self):
        estado, datos, _ = self.pedir("GET", "/../../.env")
        self.assertEqual(estado, 404)
        self.assertIn("error", datos)

    def test_host_ajeno_rechazado(self):
        estado, datos, _ = self.pedir("GET", "/api/tareas", cabeceras={"Host": "atacante.example:8000"})
        self.assertEqual(estado, 403)
        self.assertEqual(datos["error"], "Host no permitido.")

    def test_cabeceras_de_seguridad_y_sin_cors(self):
        _, _, resp = self.pedir("GET", "/api/tareas")
        self.assertEqual(resp.getheader("X-Content-Type-Options"), "nosniff")
        self.assertIsNone(resp.getheader("Access-Control-Allow-Origin"))


class TestTareas(BaseWeb):
    def test_lista_vacia(self):
        self.assertEqual(self.pedir("GET", "/api/tareas")[:2], (200, []))

    def test_crear_y_listar(self):
        estado, t, _ = self.pedir("POST", "/api/tareas", {
            "titulo": "Enviar informe al cliente", "descripcion": "", "fecha_limite": "2999-01-31"})
        self.assertEqual(estado, 201)
        self.assertEqual((t["id"], t["categoria"], t["prioridad"]), (1, "trabajo", "alta"))
        self.assertFalse(t["vencida"])
        _, tareas, _ = self.pedir("GET", "/api/tareas")
        self.assertEqual([x["titulo"] for x in tareas], ["Enviar informe al cliente"])
        self.assertTrue(self.ruta_tareas.exists())  # escribe en la ruta indicada, no en data/

    def test_marca_vencida(self):
        _, t, _ = self.pedir("POST", "/api/tareas", {"titulo": "Pagar luz", "fecha_limite": "2020-01-01"})
        self.assertTrue(t["vencida"])

    def test_completar(self):
        self.pedir("POST", "/api/tareas", {"titulo": "Pagar luz", "fecha_limite": "2020-01-01"})
        estado, t, _ = self.pedir("POST", "/api/tareas/1/completar", {})
        self.assertEqual(estado, 200)
        self.assertEqual(t["estado"], "hecha")
        self.assertFalse(t["vencida"])

    def test_completar_inexistente_404(self):
        estado, datos, _ = self.pedir("POST", "/api/tareas/99/completar", {})
        self.assertEqual(estado, 404)
        self.assertIn("#99", datos["error"])

    def test_titulo_vacio_400(self):
        for cuerpo in ({}, {"titulo": ""}, {"titulo": "   "}, {"titulo": 5}):
            estado, datos, _ = self.pedir("POST", "/api/tareas", cuerpo)
            self.assertEqual(estado, 400, cuerpo)
            self.assertIn("error", datos)

    def test_fecha_invalida_400(self):
        for fecha in ("10/02/2026", "2026-13-01", "mañana"):
            estado, datos, _ = self.pedir("POST", "/api/tareas", {"titulo": "X", "fecha_limite": fecha})
            self.assertEqual(estado, 400, fecha)
            self.assertIn("AAAA-MM-DD", datos["error"])
        self.assertFalse(self.ruta_tareas.exists())


class TestEditarTareas(BaseWeb):
    def setUp(self):
        super().setUp()
        self.pedir("POST", "/api/tareas", {"titulo": "Comprar pan", "descripcion": "", "fecha_limite": "2999-01-31"})

    def test_editar_recalcula_categoria(self):
        estado, t, _ = self.pedir("PUT", "/api/tareas/1", {
            "titulo": "Pagar la factura", "descripcion": "urgente", "fecha_limite": "2999-02-01"})
        self.assertEqual(estado, 200)
        self.assertEqual((t["titulo"], t["descripcion"], t["fecha_limite"]),
                         ("Pagar la factura", "urgente", "2999-02-01"))
        self.assertEqual((t["categoria"], t["prioridad"]), ("finanzas", "critica"))
        _, tareas, _ = self.pedir("GET", "/api/tareas")
        self.assertEqual(tareas[0]["titulo"], "Pagar la factura")  # quedó guardado

    def test_editar_quita_la_fecha(self):
        _, t, _ = self.pedir("PUT", "/api/tareas/1", {"titulo": "Comprar pan", "fecha_limite": None})
        self.assertIsNone(t["fecha_limite"])

    def test_editar_inexistente_404(self):
        estado, datos, _ = self.pedir("PUT", "/api/tareas/99", {"titulo": "X"})
        self.assertEqual(estado, 404)
        self.assertIn("#99", datos["error"])

    def test_editar_datos_invalidos_400(self):
        for cuerpo in ({"titulo": ""}, {"titulo": "X", "fecha_limite": "31/01/2999"}, {"titulo": ["X"]}):
            estado, _, _ = self.pedir("PUT", "/api/tareas/1", cuerpo)
            self.assertEqual(estado, 400, cuerpo)
        _, tareas, _ = self.pedir("GET", "/api/tareas")
        self.assertEqual(tareas[0]["titulo"], "Comprar pan")  # nada cambió

    def test_editar_exige_json(self):
        estado, _, _ = self.pedir("PUT", "/api/tareas/1", crudo=b"titulo=X",
                                  cabeceras={"Content-Type": "application/x-www-form-urlencoded"})
        self.assertEqual(estado, 415)

    def test_metodo_no_soportado(self):
        estado, _, _ = self.pedir("PUT", "/api/gastos", {"monto": "1"})
        self.assertEqual(estado, 404)


class TestSubtareas(BaseWeb):
    def setUp(self):
        super().setUp()
        self.pedir("POST", "/api/tareas", {"titulo": "Mudanza"})

    def test_crear_subtarea(self):
        estado, s, _ = self.pedir("POST", "/api/tareas", {"titulo": "Embalar libros", "padre_id": 1})
        self.assertEqual(estado, 201)
        self.assertEqual(s["padre_id"], 1)
        _, tareas, _ = self.pedir("GET", "/api/tareas")
        self.assertEqual([t["padre_id"] for t in tareas], [None, 1])

    def test_padre_invalido_400(self):
        self.pedir("POST", "/api/tareas", {"titulo": "Embalar libros", "padre_id": 1})
        casos = {"inexistente": 99, "subtarea de subtarea": 2, "texto": "1", "booleano": True}
        for nombre, padre in casos.items():
            estado, datos, _ = self.pedir("POST", "/api/tareas", {"titulo": "X", "padre_id": padre})
            self.assertEqual(estado, 400, nombre)
            self.assertIn("error", datos)
        _, tareas, _ = self.pedir("GET", "/api/tareas")
        self.assertEqual(len(tareas), 2)

    def test_no_completar_principal_con_subtareas_pendientes(self):
        self.pedir("POST", "/api/tareas", {"titulo": "Embalar libros", "padre_id": 1})
        estado, datos, _ = self.pedir("POST", "/api/tareas/1/completar", {})
        self.assertEqual(estado, 400)
        self.assertIn("#2", datos["error"])
        self.assertEqual(self.pedir("POST", "/api/tareas/2/completar", {})[0], 200)
        estado, t, _ = self.pedir("POST", "/api/tareas/1/completar", {})
        self.assertEqual((estado, t["estado"]), (200, "hecha"))


class TestGastos(BaseWeb):
    def test_registrar_en_centimos(self):
        estado, g, _ = self.pedir("POST", "/api/gastos", {"monto": "12.50", "nota": "almuerzo", "fecha": "2026-01-15"})
        self.assertEqual(estado, 201)
        self.assertEqual((g["monto_centimos"], g["categoria"], g["soles"]), (1250, "comida", "S/ 12.50"))
        _, gastos, _ = self.pedir("GET", "/api/gastos")
        self.assertEqual(len(gastos), 1)

    def test_fecha_por_defecto_hoy(self):
        _, g, _ = self.pedir("POST", "/api/gastos", {"monto": 5, "nota": "taxi"})
        self.assertEqual(g["fecha"], date.today().isoformat())

    def test_montos_invalidos_400(self):
        for monto in ("0", "-5", "abc", "12.505", "", None, True, "1e999999", "NaN", "200000"):
            estado, datos, _ = self.pedir("POST", "/api/gastos", {"monto": monto, "nota": "x"})
            self.assertEqual(estado, 400, monto)
            self.assertIn("error", datos)
        self.assertFalse(self.ruta_gastos.exists())

    def test_fechas_invalidas_400(self):
        for fecha in ("2999-01-01", "15/01/2026"):
            estado, datos, _ = self.pedir("POST", "/api/gastos", {"monto": "5", "fecha": fecha})
            self.assertEqual(estado, 400, fecha)
            self.assertIn("fecha", datos["error"])


class TestMovimientos(BaseWeb):
    """Fase 2: ingresos, dólares con tipo de cambio escrito por el usuario, editar y eliminar."""

    def test_catalogo(self):
        _, c, _ = self.pedir("GET", "/api/categorias")
        self.assertEqual(c["ingreso"], ["sueldo", "honorarios", "ventas", "otros"])
        self.assertIn("comida", c["gasto"])
        self.assertEqual(c["monedas"], ["PEN", "USD"])

    def test_ingreso_en_soles(self):
        estado, i, _ = self.pedir("POST", "/api/ingresos", {
            "monto": "3500", "categoria": "sueldo", "nota": "Sueldo de diciembre", "fecha": "2026-01-30"})
        self.assertEqual(estado, 201)
        self.assertEqual((i["tipo"], i["monto_centimos"], i["moneda"], i["soles"]), ("ingreso", 350000, "PEN", "S/ 3500.00"))
        self.assertTrue(self.ruta_gastos.with_name("ingresos.json").exists())  # junto a los gastos
        self.assertFalse(self.ruta_gastos.exists())

    def test_ingreso_exige_categoria_valida(self):
        for categoria in (None, "", "herencia"):
            estado, datos, _ = self.pedir("POST", "/api/ingresos", {"monto": "10", "categoria": categoria})
            self.assertEqual(estado, 400, categoria)
            self.assertIn("Categoría", datos["error"])

    def test_gasto_en_dolares(self):
        estado, g, _ = self.pedir("POST", "/api/gastos", {
            "monto": "100", "moneda": "USD", "tipo_cambio": "3.7512", "nota": "Curso en línea", "fecha": "2026-01-10"})
        self.assertEqual(estado, 201)
        self.assertEqual((g["monto_centimos"], g["monto_original_centimos"], g["tipo_cambio"]), (37512, 10000, 37512))
        self.assertEqual((g["soles"], g["original"], g["tipo_cambio_texto"]), ("S/ 375.12", "US$ 100.00", "3.7512"))

    def test_dolares_validaciones(self):
        casos = {
            "sin tipo de cambio": {"monto": "10", "moneda": "USD"},
            "tipo de cambio en soles": {"monto": "10", "moneda": "PEN", "tipo_cambio": "3.7"},
            "tipo de cambio cero": {"monto": "10", "moneda": "USD", "tipo_cambio": "0"},
            "tipo de cambio enorme": {"monto": "10", "moneda": "USD", "tipo_cambio": "1e999999"},
            "cinco decimales": {"monto": "10", "moneda": "USD", "tipo_cambio": "3.75123"},
            "moneda desconocida": {"monto": "10", "moneda": "EUR"},
            "tipo de cambio booleano": {"monto": "10", "moneda": "USD", "tipo_cambio": True},
            "convertido supera el máximo": {"monto": "90000", "moneda": "USD", "tipo_cambio": "3.8"},
        }
        for nombre, cuerpo in casos.items():
            estado, datos, _ = self.pedir("POST", "/api/gastos", {**cuerpo, "nota": "x"})
            self.assertEqual(estado, 400, nombre)
            self.assertIn("error", datos)
        self.assertFalse(self.ruta_gastos.exists())

    def test_categoria_manual_del_gasto(self):
        _, g, _ = self.pedir("POST", "/api/gastos", {"monto": "20", "nota": "Taxi", "categoria": "ocio"})
        self.assertEqual(g["categoria"], "ocio")
        _, g, _ = self.pedir("POST", "/api/gastos", {"monto": "20", "nota": "Taxi"})
        self.assertEqual(g["categoria"], "transporte")  # sin categoría: automática
        estado, _, _ = self.pedir("POST", "/api/gastos", {"monto": "20", "nota": "Taxi", "categoria": "viajes"})
        self.assertEqual(estado, 400)

    def test_editar_gasto_a_dolares_y_volver(self):
        self.pedir("POST", "/api/gastos", {"monto": "12.50", "nota": "almuerzo", "fecha": "2026-01-15"})
        estado, g, _ = self.pedir("PUT", "/api/gastos/1", {
            "monto": "10", "moneda": "USD", "tipo_cambio": "3.8", "nota": "almuerzo de trabajo",
            "fecha": "2026-01-16", "categoria": "comida"})
        self.assertEqual(estado, 200)
        self.assertEqual((g["id"], g["monto_centimos"], g["moneda"], g["fecha"]), (1, 3800, "USD", "2026-01-16"))
        _, g, _ = self.pedir("PUT", "/api/gastos/1", {"monto": "15", "nota": "almuerzo", "fecha": "2026-01-16"})
        self.assertEqual((g["monto_centimos"], g["moneda"], g["monto_original_centimos"], g["tipo_cambio"]),
                         (1500, "PEN", None, None))
        _, gastos, _ = self.pedir("GET", "/api/gastos")
        self.assertEqual(len(gastos), 1)

    def test_editar_invalido_no_cambia_nada(self):
        self.pedir("POST", "/api/ingresos", {"monto": "100", "categoria": "ventas", "fecha": "2026-01-15"})
        estado, _, _ = self.pedir("PUT", "/api/ingresos/1", {"monto": "-1", "categoria": "ventas"})
        self.assertEqual(estado, 400)
        _, ingresos, _ = self.pedir("GET", "/api/ingresos")
        self.assertEqual(ingresos[0]["monto_centimos"], 10000)

    def test_eliminar(self):
        self.pedir("POST", "/api/gastos", {"monto": "1", "nota": "a"})
        self.pedir("POST", "/api/gastos", {"monto": "2", "nota": "b"})
        estado, r, _ = self.pedir("DELETE", "/api/gastos/1")
        self.assertEqual((estado, r), (200, {"eliminado": 1, "tipo": "gasto"}))
        _, gastos, _ = self.pedir("GET", "/api/gastos")
        self.assertEqual([g["id"] for g in gastos], [2])
        _, nuevo, _ = self.pedir("POST", "/api/gastos", {"monto": "3", "nota": "c"})
        self.assertEqual(nuevo["id"], 3)

    def test_inexistentes_404(self):
        for metodo, ruta, cuerpo in (("PUT", "/api/gastos/9", {"monto": "1"}), ("DELETE", "/api/ingresos/9", None),
                                     ("DELETE", "/api/tareas/1", None)):
            estado, _, _ = self.pedir(metodo, ruta, cuerpo)
            self.assertEqual(estado, 404, ruta)

    def test_filtro_por_mes(self):
        self.pedir("POST", "/api/gastos", {"monto": "1", "nota": "enero", "fecha": "2026-01-31"})
        self.pedir("POST", "/api/gastos", {"monto": "2", "nota": "febrero", "fecha": "2026-02-01"})
        self.pedir("POST", "/api/gastos", {"monto": "3", "nota": "febrero tarde", "fecha": "2026-02-20"})
        _, gastos, _ = self.pedir("GET", "/api/gastos?mes=2026-02")
        self.assertEqual([g["nota"] for g in gastos], ["febrero tarde", "febrero"])  # más reciente primero
        for mes in ("2026-13", "2026-2", "febrero"):
            self.assertEqual(self.pedir("GET", "/api/gastos?mes=" + mes)[0], 400, mes)


class TestEventos(BaseWeb):
    """Fase 3: eventos con detalles e invitados; cancelar no es lo mismo que eliminar."""

    EVENTO = {"titulo": "Reunión con el cliente", "inicio": "2999-01-20T10:00", "fin": "2999-01-20T11:00",
              "lugar": "Oficina", "invitados": ["Ana@Ejemplo.com"]}

    def test_crear_y_listar(self):
        estado, e, _ = self.pedir("POST", "/api/eventos", self.EVENTO)
        self.assertEqual(estado, 201)
        self.assertEqual((e["id"], e["invitados"], e["estado"], e["pasado"]), (1, ["ana@ejemplo.com"], "confirmado", False))
        self.assertTrue(self.ruta_tareas.with_name("eventos.json").exists())  # junto a las tareas
        self.pedir("POST", "/api/eventos", {**self.EVENTO, "titulo": "Antes", "inicio": "2999-01-19T08:00",
                                            "fin": "2999-01-19T09:00"})
        self.pedir("POST", "/api/eventos", {**self.EVENTO, "titulo": "Pasado", "inicio": "2020-01-01T08:00",
                                            "fin": "2020-01-01T09:00"})
        _, eventos, _ = self.pedir("GET", "/api/eventos")
        self.assertEqual([(x["titulo"], x["pasado"]) for x in eventos],
                         [("Pasado", True), ("Antes", False), ("Reunión con el cliente", False)])

    def test_editar_detalles_e_invitados(self):
        self.pedir("POST", "/api/eventos", self.EVENTO)
        estado, e, _ = self.pedir("PUT", "/api/eventos/1", {
            **self.EVENTO, "titulo": "Reunión reprogramada", "inicio": "2999-01-21T15:00", "fin": "2999-01-21T16:30",
            "invitados": ["luis@ejemplo.pe", "maria@ejemplo.com"]})
        self.assertEqual(estado, 200)
        self.assertEqual((e["titulo"], e["inicio"], e["fin"], e["invitados"]),
                         ("Reunión reprogramada", "2999-01-21T15:00", "2999-01-21T16:30",
                          ["luis@ejemplo.pe", "maria@ejemplo.com"]))
        _, e, _ = self.pedir("PUT", "/api/eventos/1", {**self.EVENTO, "invitados": []})
        self.assertEqual(e["invitados"], [])

    def test_validaciones_400(self):
        casos = {
            "sin título": {**self.EVENTO, "titulo": ""},
            "sin fin": {k: v for k, v in self.EVENTO.items() if k != "fin"},
            "fin antes del inicio": {**self.EVENTO, "fin": "2999-01-20T09:00"},
            "fecha no ISO": {**self.EVENTO, "inicio": "20/01/2999 10:00"},
            "correo no válido": {**self.EVENTO, "invitados": ["ana-ejemplo.com"]},
            "invitados no lista": {**self.EVENTO, "invitados": "ana@ejemplo.com"},
        }
        for nombre, cuerpo in casos.items():
            estado, datos, _ = self.pedir("POST", "/api/eventos", cuerpo)
            self.assertEqual(estado, 400, nombre)
            self.assertIn("error", datos)
        self.assertFalse(self.ruta_tareas.with_name("eventos.json").exists())

    def test_cancelar_no_es_eliminar(self):
        self.pedir("POST", "/api/eventos", self.EVENTO)
        estado, e, _ = self.pedir("POST", "/api/eventos/1/cancelar", {})
        self.assertEqual((estado, e["estado"]), (200, "cancelado"))
        _, eventos, _ = self.pedir("GET", "/api/eventos")
        self.assertEqual([x["estado"] for x in eventos], ["cancelado"])  # sigue en la agenda
        self.assertEqual(self.pedir("POST", "/api/eventos/1/cancelar", {})[0], 400)
        _, e, _ = self.pedir("POST", "/api/eventos/1/reactivar", {})
        self.assertEqual(e["estado"], "confirmado")
        estado, r, _ = self.pedir("DELETE", "/api/eventos/1")
        self.assertEqual((estado, r), (200, {"eliminado": 1, "tipo": "evento"}))
        self.assertEqual(self.pedir("GET", "/api/eventos")[1], [])

    def test_inexistente_404(self):
        for metodo, ruta, cuerpo in (("PUT", "/api/eventos/9", self.EVENTO), ("DELETE", "/api/eventos/9", None),
                                     ("POST", "/api/eventos/9/cancelar", {}), ("POST", "/api/eventos/9/borrar", {})):
            self.assertEqual(self.pedir(metodo, ruta, cuerpo)[0], 404, ruta)

    def test_resumen_de_eventos(self):
        from datetime import datetime
        ahora = datetime.now()
        def hora(delta_horas):
            return (ahora + timedelta(hours=delta_horas)).strftime("%Y-%m-%dT%H:%M")
        self.pedir("POST", "/api/eventos", {"titulo": "En curso", "inicio": hora(-1), "fin": hora(1)})
        self.pedir("POST", "/api/eventos", {"titulo": "Mañana", "inicio": hora(24), "fin": hora(25)})
        self.pedir("POST", "/api/eventos", {"titulo": "Cancelado", "inicio": hora(2), "fin": hora(3)})
        self.pedir("POST", "/api/eventos/3/cancelar", {})
        self.pedir("POST", "/api/eventos", {"titulo": "Dentro de 10 días", "inicio": hora(240), "fin": hora(241)})
        self.pedir("POST", "/api/eventos", {"titulo": "Terminado", "inicio": hora(-3), "fin": hora(-2)})
        _, r, _ = self.pedir("GET", "/api/resumen")
        c = r["calendarizacion"]
        self.assertEqual([e["titulo"] for e in c["eventos_proximos"]], ["En curso", "Mañana"])
        self.assertNotIn("eventos_proximos", r["finanzas"])
        mes = ahora.strftime("%Y-%m")
        creados = [(hora(-1), "confirmado"), (hora(24), "confirmado"), (hora(2), "cancelado"),
                   (hora(240), "confirmado"), (hora(-3), "confirmado")]
        self.assertEqual(c["eventos_mes"], sum(1 for i, s in creados if i.startswith(mes) and s == "confirmado"))
        self.assertEqual(c["eventos_cancelados_mes"], sum(1 for i, s in creados if i.startswith(mes) and s == "cancelado"))


class TestResumen(BaseWeb):
    def test_resumen_del_mes(self):
        hoy = date.today().isoformat()
        self.pedir("POST", "/api/gastos", {"monto": "12.50", "nota": "almuerzo", "fecha": hoy})
        self.pedir("POST", "/api/gastos", {"monto": "5", "nota": "taxi", "fecha": hoy})
        self.pedir("POST", "/api/gastos", {"monto": "100", "nota": "cine", "fecha": "2020-01-01"})
        self.pedir("POST", "/api/tareas", {"titulo": "Pagar luz", "fecha_limite": "2020-01-01"})
        estado, r, _ = self.pedir("GET", "/api/resumen")
        self.assertEqual(estado, 200)
        self.assertEqual(set(r), {"mes", "finanzas", "calendarizacion"})  # dos bloques separados
        f = r["finanzas"]
        self.assertEqual(f["gastos_por_categoria"], [
            {"categoria": "comida", "centimos": 1250, "soles": "S/ 12.50"},
            {"categoria": "transporte", "centimos": 500, "soles": "S/ 5.00"},
        ])
        self.assertEqual((f["gastos_centimos"], f["gastos_soles"]), (1750, "S/ 17.50"))
        self.assertNotIn("tareas_pendientes", f)
        self.assertEqual((f["ingresos_centimos"], f["saldo_centimos"], f["saldo_soles"]), (0, -1750, "-S/ 17.50"))
        c = r["calendarizacion"]
        self.assertEqual((c["tareas_pendientes"], c["tareas_vencidas"]), (1, 1))
        self.assertNotIn("gastos_centimos", c)

    def test_saldo_con_ingresos_en_dolares(self):
        hoy = date.today().isoformat()
        self.pedir("POST", "/api/ingresos", {"monto": "1000", "categoria": "honorarios", "moneda": "USD",
                                             "tipo_cambio": "3.75", "fecha": hoy})
        self.pedir("POST", "/api/ingresos", {"monto": "500", "categoria": "ventas", "fecha": hoy})
        self.pedir("POST", "/api/gastos", {"monto": "250", "nota": "mercado", "fecha": hoy})
        _, r, _ = self.pedir("GET", "/api/resumen")
        f = r["finanzas"]
        self.assertEqual(f["ingresos_por_categoria"], [
            {"categoria": "honorarios", "centimos": 375000, "soles": "S/ 3750.00"},
            {"categoria": "ventas", "centimos": 50000, "soles": "S/ 500.00"},
        ])
        self.assertEqual((f["ingresos_centimos"], f["gastos_centimos"], f["saldo_soles"]),
                         (425000, 25000, "S/ 4000.00"))

    def test_tareas_proximas(self):
        hoy = date.today()
        for titulo, dias in (("Dentro de 8 días", 8), ("Dentro de 3 días", 3), ("Hoy", 0), ("Ayer", -1)):
            self.pedir("POST", "/api/tareas", {"titulo": titulo,
                                               "fecha_limite": (hoy + timedelta(days=dias)).isoformat()})
        self.pedir("POST", "/api/tareas", {"titulo": "Mañana pero hecha",
                                           "fecha_limite": (hoy + timedelta(days=1)).isoformat()})
        self.pedir("POST", "/api/tareas/5/completar", {})
        _, r, _ = self.pedir("GET", "/api/resumen")
        proximas = r["calendarizacion"]["tareas_proximas"]
        self.assertEqual([t["titulo"] for t in proximas], ["Hoy", "Dentro de 3 días"])


class TestResumenSemanal(BaseWeb):
    def test_devuelve_el_markdown_como_texto(self):
        texto = "# Resumen semanal\n\n**Alerta:** <script>x</script> S/ 12.50\n"
        self.ruta_semanal.write_bytes(texto.encode("utf-8"))  # sin traducir \n a \r\n en Windows
        estado, datos, resp = self.pedir("GET", "/api/resumen-semanal")
        self.assertEqual(estado, 200)
        self.assertTrue(resp.getheader("Content-Type").startswith("application/json"))
        self.assertEqual(datos["contenido"], texto)
        self.assertRegex(datos["actualizado"], r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$")

    def test_sin_archivo_404(self):
        estado, datos, _ = self.pedir("GET", "/api/resumen-semanal")
        self.assertEqual(estado, 404)
        self.assertIn("/resumen-semanal", datos["error"])

    def test_archivo_demasiado_grande_o_no_utf8(self):
        self.ruta_semanal.write_bytes(b"x" * (web.MAX_RESUMEN_SEMANAL + 1))
        estado, datos, _ = self.pedir("GET", "/api/resumen-semanal")
        self.assertEqual(estado, 500)
        self.assertIn("máximo", datos["error"])
        self.ruta_semanal.write_bytes(b"\xff\xfe resumen")
        estado, datos, _ = self.pedir("GET", "/api/resumen-semanal")
        self.assertEqual(estado, 500)
        self.assertIn("UTF-8", datos["error"])

    def test_solo_lectura(self):
        self.ruta_semanal.write_text("original", encoding="utf-8")
        for metodo in ("POST", "PUT", "DELETE"):
            estado, _, _ = self.pedir(metodo, "/api/resumen-semanal", cuerpo={"contenido": "x"})
            self.assertIn(estado, (404, 405), metodo)
        self.assertEqual(self.ruta_semanal.read_text(encoding="utf-8"), "original")

    def test_pagina_tiene_el_panel(self):
        _, html, _ = self.pedir("GET", "/")
        self.assertIn("Resumen semanal", html)
        self.assertIn("/api/resumen-semanal", html)
        self.assertNotIn("innerHTML", html)


class TestPestanas(BaseWeb):
    def test_cada_pestana_controla_un_panel(self):
        _, html, _ = self.pedir("GET", "/")
        paneles = re.findall(r'role="tab" id="[^"]+" aria-controls="([^"]+)"', html)
        self.assertEqual(paneles, ["finanzas", "movimientos", "calendarizacion", "resumen-semanal", "agentes"])
        for panel in paneles:
            self.assertRegex(html, rf'<section [^>]*id="{panel}" role="tabpanel"')


class TestEntradaInvalida(BaseWeb):
    def test_json_invalido_400(self):
        estado, datos, _ = self.pedir("POST", "/api/tareas", crudo=b"{no es json",
                                      cabeceras={"Content-Type": "application/json"})
        self.assertEqual(estado, 400)
        self.assertIn("JSON", datos["error"])

    def test_cuerpo_no_objeto_400(self):
        estado, _, _ = self.pedir("POST", "/api/tareas", ["titulo"])
        self.assertEqual(estado, 400)

    def test_content_type_incorrecto_415(self):
        estado, _, _ = self.pedir("POST", "/api/tareas", crudo=b"titulo=X",
                                  cabeceras={"Content-Type": "application/x-www-form-urlencoded"})
        self.assertEqual(estado, 415)
        self.assertFalse(self.ruta_tareas.exists())

    def test_cuerpo_demasiado_grande_413(self):
        # Se rechaza por el Content-Length declarado, antes de leer el cuerpo.
        estado, _, _ = self.pedir("POST", "/api/tareas", crudo=b"{}", cabeceras={
            "Content-Type": "application/json", "Content-Length": str(web.MAX_CUERPO + 1)})
        self.assertEqual(estado, 413)
        self.assertFalse(self.ruta_tareas.exists())

    def test_errores_con_cuerpo_sin_leer_llegan_al_cliente(self):
        # Regresión: al responder sin leer el cuerpo, Windows cortaba la conexión (WinError 10053)
        # y el cliente perdía la respuesta de forma intermitente. Se repite para que el fallo aflore.
        casos = [
            ("POST", "/api/no-existe", b'{"a": 1}', {"Content-Type": "application/json"}, 404),
            ("POST", "/api/tareas", b"titulo=X", {"Content-Type": "text/plain"}, 415),
            ("POST", "/api/tareas", b"{}", {"Content-Type": "application/json",
                                            "Content-Length": str(web.MAX_CUERPO + 1)}, 413),
            ("POST", "/api/tareas", b'{"titulo": "X"}', {"Host": "atacante.example:8000",
                                                         "Content-Type": "application/json"}, 403),
        ]
        for _ in range(15):
            for metodo, ruta, cuerpo, cabeceras, esperado in casos:
                estado, datos, _ = self.pedir(metodo, ruta, crudo=cuerpo, cabeceras=cabeceras)
                self.assertEqual(estado, esperado, ruta)
                self.assertIn("error", datos)

    def test_datos_corruptos_500_sin_traceback(self):
        self.ruta_tareas.write_text("{roto", encoding="utf-8")
        estado, datos, _ = self.pedir("GET", "/api/tareas")
        self.assertEqual(estado, 500)
        self.assertIn("formato esperado", datos["error"])
        self.assertNotIn("Traceback", datos["error"])


if __name__ == "__main__":
    unittest.main()
