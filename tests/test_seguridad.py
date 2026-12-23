"""Pruebas de las correcciones de la revisión de seguridad de agenda_personal/."""
import contextlib
import io
import json
import re
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

from agenda_personal import cli, config, storage
from agenda_personal.calendario import exportar_ics
from agenda_personal.gastos import Gasto, a_centimos, registrar_gasto
from agenda_personal.notificaciones import notificar
from agenda_personal.tareas import Tarea, crear_tarea, vencida
from agenda_personal.validacion import limpiar_texto, validar_fecha

RAIZ = Path(__file__).resolve().parent.parent


def ejecutar(*argumentos):
    salida, errores = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(salida), contextlib.redirect_stderr(errores):
        codigo = cli.main(list(argumentos))
    return codigo, salida.getvalue(), errores.getvalue()


class TestSinClaves(unittest.TestCase):
    def test_config_sin_credenciales(self):
        self.assertFalse(hasattr(config, "API_KEY_NOTIFICACIONES"))

    def test_ningun_modulo_tiene_claves_escritas(self):
        patron = re.compile(r"sk-[A-Za-z0-9_-]{8,}")
        for archivo in (RAIZ / "agenda_personal").glob("**/*.py"):
            self.assertIsNone(patron.search(archivo.read_text(encoding="utf-8")), archivo.name)


class TestValidacion(unittest.TestCase):
    def test_limpiar_texto(self):
        self.assertEqual(limpiar_texto("  Pago\r\nBEGIN:VALARM\x1b[31m "), "Pago BEGIN:VALARM [31m")
        self.assertEqual(len(limpiar_texto("x" * 5000, 200)), 200)

    def test_validar_fecha(self):
        self.assertEqual(validar_fecha("2026-02-10"), "2026-02-10")
        self.assertIsNone(validar_fecha(None))
        for mala in ("10/02/2026", "2026-02-30", "20\rATTACH", ""):
            with self.assertRaises(ValueError, msg=repr(mala)):
                validar_fecha(mala)
        with self.assertRaises(ValueError):
            validar_fecha("2026-12-18", hoy=date(2026, 12, 17), permitir_futura=False)


class TestCalendario(unittest.TestCase):
    def test_no_se_inyectan_lineas(self):
        t = Tarea(1, "Pago\rBEGIN:VALARM", "a\r\nATTACH:http://x\x00", "personal", fecha_limite="2026-02-10")
        ics = exportar_ics([t])
        self.assertNotIn("\x00", ics)
        lineas = ics.split("\r\n")
        self.assertFalse(any("\r" in l or "\n" in l for l in lineas))
        self.assertFalse(any(l.startswith(("BEGIN:VALARM", "ATTACH")) for l in lineas))
        self.assertIn("SUMMARY:Pago\\nBEGIN:VALARM", ics)

    def test_fecha_invalida_no_se_exporta(self):
        t = Tarea(1, "X", "y", "personal", fecha_limite="20\rATTACH")
        self.assertNotIn("VEVENT", exportar_ics([t]))


class TestTareas(unittest.TestCase):
    def test_limite_invalido(self):
        with self.assertRaises(ValueError):
            crear_tarea(1, "Pagar luz", "x", "personal", "mañana")

    def test_textos_limpios(self):
        t = crear_tarea(1, " Pagar\x1b[2J luz ", "a\r\nb", "personal", "2026-02-10")
        self.assertEqual((t.titulo, t.descripcion), ("Pagar [2J luz", "a b"))

    def test_prioridad_desconocida_no_rompe(self):
        self.assertFalse(vencida(Tarea(1, "X", "y", "p", prioridad="rara")))


class TestMontos(unittest.TestCase):
    def test_montos_invalidos(self):
        for malo in ("NaN", "Infinity", "-Infinity", "sNaN", "1e12", "12.505", "100000.01", "", "1.234.50"):
            with self.assertRaises(ValueError, msg=malo):
                a_centimos(malo)

    def test_exponentes_enormes_son_value_error(self):
        # Antes '1e999999' lanzaba decimal.Overflow (no es ValueError) y la CLI mostraba un traceback.
        for malo in ("1e999999", "1E+999990", "-1e999999"):
            with self.assertRaises(ValueError, msg=malo):
                a_centimos(malo)

    def test_montos_validos(self):
        self.assertEqual(a_centimos("12,5"), 1250)
        self.assertEqual(a_centimos("12.500"), 1250)
        self.assertEqual(a_centimos("100000"), 10_000_000)

    def test_fecha_del_gasto(self):
        with self.assertRaises(ValueError):
            registrar_gasto(1, "10", "taxi", "ayer")
        with self.assertRaises(ValueError):
            registrar_gasto(1, "10", "taxi", "2999-01-01")
        self.assertEqual(registrar_gasto(1, "10", "taxi", "2026-01-05").fecha, "2026-01-05")


class TestStorage(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def escribir(self, nombre, contenido):
        ruta = self.dir / nombre
        ruta.write_text(contenido if isinstance(contenido, str) else json.dumps(contenido), encoding="utf-8")
        return ruta

    def test_datos_corruptos_dan_error_claro(self):
        casos = {"roto.json": "{no es json", "objeto.json": {"id": 1},
                 "extra.json": [{"id": 1, "titulo": "x", "descripcion": "", "proyecto": "p", "admin": True}],
                 "estado.json": [{"id": 1, "titulo": "x", "descripcion": "", "proyecto": "p", "estado": "borrada"}],
                 "prioridad.json": [{"id": 1, "titulo": "x", "descripcion": "", "proyecto": "p", "prioridad": "x"}],
                 "falta.json": [{"id": 1}]}
        for nombre, contenido in casos.items():
            with self.assertRaises(storage.ErrorDatos, msg=nombre):
                storage.cargar(self.escribir(nombre, contenido))
        with self.assertRaises(storage.ErrorDatos):
            storage.cargar_gastos(self.escribir("g.json", [{"id": 1, "monto_centimos": "mucho",
                                                            "categoria": "ocio", "nota": "", "fecha": "2026-01-01"}]))

    def test_demo_sigue_cargando(self):
        self.assertTrue(storage.cargar(RAIZ / "data" / "tareas_demo.json"))
        storage.cargar_gastos(RAIZ / "data" / "gastos_demo.json")

    def test_escritura_atomica(self):
        ruta = self.dir / "tareas.json"
        storage.guardar([Tarea(1, "Original", "", "p")], ruta)
        with mock.patch("agenda_personal.storage.json.dump", side_effect=RuntimeError("corte")):
            with self.assertRaises(RuntimeError):
                storage.guardar([Tarea(1, "Nueva", "", "p")], ruta)
        self.assertEqual(storage.cargar(ruta)[0].titulo, "Original")
        self.assertEqual(list(self.dir.iterdir()), [ruta])  # sin temporales sueltos


class TestCli(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)
        self.datos = str(self.dir / "tareas.json")
        self.gastos = str(self.dir / "gastos.json")
        storage.guardar([Tarea(1, "Pagar luz", "", "p", fecha_limite="2026-02-10")], self.datos)

    def tearDown(self):
        self._tmp.cleanup()

    def cli(self, *argumentos):
        return ejecutar("--datos", self.datos, "--gastos", self.gastos, *argumentos)

    def test_completar_id_inexistente(self):
        codigo, _, errores = self.cli("completar", "99")
        self.assertEqual(codigo, 1)
        self.assertIn("No existe la tarea #99", errores)
        self.assertIn("Usa 'listar'", errores)

    def test_completar_guarda_la_tarea_hecha(self):
        codigo, salida, _ = self.cli("completar", "1")
        self.assertEqual(codigo, 0)
        self.assertIn("Tarea #1 hecha", salida)
        self.assertEqual(storage.cargar(self.datos)[0].estado, "hecha")

    def test_gasto_con_exponente_enorme_sin_traceback(self):
        codigo, _, errores = self.cli("gasto", "1e999999", "taxi")
        self.assertEqual(codigo, 1)
        self.assertIn("máximo permitido", errores)
        self.assertNotIn("Traceback", errores)

    def test_errores_de_validacion_sin_traceback(self):
        self.assertEqual(self.cli("gasto", "NaN", "taxi")[0], 1)
        self.assertEqual(self.cli("nueva", "X", "y", "--limite", "pronto")[0], 1)
        Path(self.datos).write_text("{roto", encoding="utf-8")
        codigo, _, errores = self.cli("listar")
        self.assertEqual(codigo, 1)
        self.assertIn("no es un JSON válido", errores)

    def test_exportar_protege_archivos(self):
        self.assertEqual(self.cli("exportar", self.datos)[0], 1)  # no es .ics
        destino = self.dir / "agenda.ics"
        self.assertEqual(self.cli("exportar", str(destino))[0], 0)
        self.assertEqual(self.cli("exportar", str(destino))[0], 1)  # ya existe
        self.assertEqual(self.cli("exportar", str(destino), "--forzar")[0], 0)
        self.assertEqual(storage.cargar(self.datos)[0].titulo, "Pagar luz")

    def test_listar_no_imprime_controles(self):
        storage.guardar([Tarea(1, "Pago\x1b[2J\rfalso", "", "p")], self.datos)
        _, salida, _ = self.cli("listar")
        self.assertNotIn("\x1b", salida)
        self.assertNotIn("\r", salida)


class TestNotificaciones(unittest.TestCase):
    def test_error_queda_registrado(self):
        t = Tarea(1, "X", "", "p")
        with mock.patch("builtins.print", side_effect=OSError("sin salida")):
            with self.assertLogs("agenda_personal.notificaciones", level="WARNING") as registro:
                self.assertFalse(notificar(t))
        self.assertIn("#1", registro.output[0])


def _tarea_dict(**cambios):
    base = {"id": 1, "titulo": "x", "descripcion": "", "proyecto": "p",
            "creado": "2026-01-05T08:00:00", "fecha_limite": "2026-01-09"}
    return {**base, **cambios}


def _gasto_dict(**cambios):
    base = {"id": 1, "monto_centimos": 500, "categoria": "ocio", "nota": "", "fecha": "2026-01-01"}
    return {**base, **cambios}


class TestCargaEstricta(unittest.TestCase):
    """Hallazgos 2, 3, 6 y 8: un archivo editado a mano no rompe la aplicación ni falsea datos."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def escribir(self, contenido, nombre="datos.json"):
        ruta = self.dir / nombre
        ruta.write_text(contenido if isinstance(contenido, str) else json.dumps(contenido), encoding="utf-8")
        return ruta

    def test_tareas_con_campos_invalidos(self):
        casos = {
            "fecha_limite numérica": _tarea_dict(fecha_limite=20260109),
            "fecha_limite no ISO": _tarea_dict(fecha_limite="09/01/2026"),
            "fecha_limite compacta": _tarea_dict(fecha_limite="20260109"),
            "creado nulo": _tarea_dict(creado=None),
            "creado no ISO": _tarea_dict(creado="ayer"),
            "titulo lista": _tarea_dict(titulo=["x"]),
            "proyecto numérico": _tarea_dict(proyecto=3),
            "id booleano": _tarea_dict(id=True),
        }
        for nombre, tarea in casos.items():
            with self.assertRaises(storage.ErrorDatos, msg=nombre):
                storage.cargar(self.escribir([tarea]))

    def test_subtareas_invalidas(self):
        casos = {
            "padre inexistente": [_tarea_dict(), _tarea_dict(id=2, padre_id=99)],
            "padre de sí misma": [_tarea_dict(padre_id=1)],
            "dos niveles": [_tarea_dict(), _tarea_dict(id=2, padre_id=1), _tarea_dict(id=3, padre_id=2)],
            "padre_id texto": [_tarea_dict(), _tarea_dict(id=2, padre_id="1")],
            "padre_id booleano": [_tarea_dict(), _tarea_dict(id=2, padre_id=True)],
        }
        for nombre, tareas in casos.items():
            with self.assertRaises(storage.ErrorDatos, msg=nombre):
                storage.cargar(self.escribir(tareas))

    def test_subtarea_valida_y_json_antiguo(self):
        tareas = storage.cargar(self.escribir([_tarea_dict(), _tarea_dict(id=2, padre_id=1)]))
        self.assertEqual([t.padre_id for t in tareas], [None, 1])  # _tarea_dict no trae padre_id: JSON antiguo

    def test_tarea_sin_fecha_limite_es_valida(self):
        self.assertIsNone(storage.cargar(self.escribir([_tarea_dict(fecha_limite=None)]))[0].fecha_limite)

    def test_gastos_con_campos_invalidos(self):
        casos = {
            "monto negativo": _gasto_dict(monto_centimos=-1),
            "monto cero": _gasto_dict(monto_centimos=0),
            "monto sobre el máximo": _gasto_dict(monto_centimos=10_000_001),
            "monto booleano": _gasto_dict(monto_centimos=True),
            "fecha no ISO": _gasto_dict(fecha="15/01/2026"),
            "fecha compacta": _gasto_dict(fecha="20260115"),
            "nota numérica": _gasto_dict(nota=5),
            "id booleano": _gasto_dict(id=True),
        }
        for nombre, gasto in casos.items():
            with self.assertRaises(storage.ErrorDatos, msg=nombre):
                storage.cargar_gastos(self.escribir([gasto]))

    def test_movimientos_en_dolares(self):
        usd = {"moneda": "USD", "monto_original_centimos": 10000, "tipo_cambio": 37500, "monto_centimos": 37500}
        self.assertEqual(storage.cargar_gastos(self.escribir([_gasto_dict(**usd)]))[0].moneda, "USD")
        casos = {
            "moneda desconocida": _gasto_dict(moneda="EUR"),
            "soles con tipo de cambio": _gasto_dict(tipo_cambio=37500),
            "dólares sin original": _gasto_dict(**{**usd, "monto_original_centimos": None}),
            "dólares sin tipo de cambio": _gasto_dict(**{**usd, "tipo_cambio": None}),
            "tipo de cambio enorme": _gasto_dict(**{**usd, "tipo_cambio": 10**9}),
            "soles que no cuadran": _gasto_dict(**{**usd, "monto_centimos": 99999}),
        }
        for nombre, gasto in casos.items():
            with self.assertRaises(storage.ErrorDatos, msg=nombre):
                storage.cargar_gastos(self.escribir([gasto]))

    def test_ingresos(self):
        ingreso = _gasto_dict(categoria="sueldo")
        self.assertEqual(storage.cargar_ingresos(self.escribir([ingreso]))[0].categoria, "sueldo")
        for nombre, malo in {"categoría de gasto": _gasto_dict(categoria="comida"),
                             "monto negativo": _gasto_dict(categoria="ventas", monto_centimos=-5),
                             "id repetido": [ingreso, ingreso]}.items():
            with self.assertRaises(storage.ErrorDatos, msg=nombre):
                storage.cargar_ingresos(self.escribir(malo if isinstance(malo, list) else [malo]))

    def test_eventos(self):
        base = {"id": 1, "titulo": "Reunión", "inicio": "2026-12-20T10:00", "fin": "2026-12-20T11:00"}
        e = storage.cargar_eventos(self.escribir([base]))[0]
        self.assertEqual((e.lugar, e.invitados, e.estado), ("", [], "confirmado"))  # valores por defecto
        casos = {
            "fin antes del inicio": {**base, "fin": "2026-12-20T09:00"},
            "inicio con segundos": {**base, "inicio": "2026-12-20T10:00:00"},
            "estado desconocido": {**base, "estado": "borrado"},
            "correo no válido": {**base, "invitados": ["x"]},
            "correo repetido": {**base, "invitados": ["a@b.co", "a@b.co"]},
            "correo sin normalizar": {**base, "invitados": ["A@B.co"]},
            "invitados no lista": {**base, "invitados": "a@b.co"},
            "título numérico": {**base, "titulo": 3},
            "id repetido": [base, base],
        }
        for nombre, malo in casos.items():
            with self.assertRaises(storage.ErrorDatos, msg=nombre):
                storage.cargar_eventos(self.escribir(malo if isinstance(malo, list) else [malo]))

    def test_gasto_antiguo_sin_moneda(self):
        g = storage.cargar_gastos(self.escribir([_gasto_dict()]))[0]
        self.assertEqual((g.moneda, g.monto_original_centimos, g.tipo_cambio), ("PEN", None, None))

    def test_ids_repetidos(self):
        with self.assertRaises(storage.ErrorDatos) as ctx:
            storage.cargar(self.escribir([_tarea_dict(), _tarea_dict(titulo="otra")]))
        self.assertIn("id repetido 1", str(ctx.exception))
        with self.assertRaises(storage.ErrorDatos):
            storage.cargar_gastos(self.escribir([_gasto_dict(), _gasto_dict(nota="otro")]))

    def test_archivo_demasiado_grande(self):
        ruta = self.escribir([_tarea_dict()])
        with mock.patch.object(storage, "MAX_ARCHIVO", 10):
            with self.assertRaises(storage.ErrorDatos) as ctx:
                storage.cargar(ruta)
        self.assertIn("tamaño máximo", str(ctx.exception))

    def test_json_muy_anidado(self):
        with self.assertRaises(storage.ErrorDatos):
            storage.cargar(self.escribir("[" * 200_000 + "]" * 200_000))

    def test_ruta_que_es_carpeta(self):
        with self.assertRaises(storage.ErrorDatos):
            storage.cargar(self.dir)


class TestInvisibles(unittest.TestCase):
    """Hallazgo 4: los caracteres de formato no sirven para disfrazar textos."""

    INVISIBLES = "\u202e\u2066\u200b\ufeff\u00ad"

    def test_limpiar_texto(self):
        self.assertEqual(limpiar_texto(f"pa{self.INVISIBLES}gar"), "pagar")
        self.assertEqual(limpiar_texto("café ñandú"), "café ñandú")  # las tildes no se tocan

    def test_crear_tarea(self):
        self.assertEqual(crear_tarea(1, "factura\u202efdp.exe", "", "p").titulo, "facturafdp.exe")

    def test_exportar_ics(self):
        t = Tarea(1, f"Pago{self.INVISIBLES}", f"x\u202ey", "p", fecha_limite="2026-02-10")
        ics = exportar_ics([t])
        self.assertIn("SUMMARY:Pago\r\n", ics)
        self.assertIn("DESCRIPTION:xy\r\n", ics)


class TestCliRobusta(unittest.TestCase):
    """Hallazgos 5 y 7: errores de archivo sin traceback y exportación sin pisar archivos."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def test_datos_en_una_carpeta(self):
        codigo, _, errores = ejecutar("--datos", str(self.dir), "listar")
        self.assertEqual(codigo, 1)
        self.assertIn("Error:", errores)
        self.assertNotIn("Traceback", errores)

    def test_no_se_puede_escribir(self):
        (self.dir / "archivo").write_text("", encoding="utf-8")
        destino = self.dir / "archivo" / "tareas.json"  # su "carpeta" es un archivo
        codigo, _, errores = ejecutar("--datos", str(destino), "nueva", "X", "y")
        self.assertEqual(codigo, 1)
        self.assertIn("no se pudo acceder al archivo", errores)
        self.assertNotIn("Traceback", errores)

    def test_ics_sin_forzar_no_pisa_un_archivo_que_aparece(self):
        destino = self.dir / "agenda.ics"
        destino.write_text("ajeno", encoding="utf-8")  # aparece tras la comprobación
        with self.assertRaises(ValueError):
            cli._escribir_ics(destino, "BEGIN:VCALENDAR\r\n", forzar=False)
        self.assertEqual(destino.read_text(encoding="utf-8"), "ajeno")

    def test_ics_con_forzar_es_atomico(self):
        destino = self.dir / "agenda.ics"
        destino.write_text("viejo", encoding="utf-8")
        cli._escribir_ics(destino, "BEGIN:VCALENDAR\r\n", forzar=True)
        self.assertEqual(destino.read_bytes(), b"BEGIN:VCALENDAR\r\n")  # sin convertir \r\n
        self.assertEqual(list(self.dir.iterdir()), [destino])  # sin temporales sueltos


if __name__ == "__main__":
    unittest.main()
