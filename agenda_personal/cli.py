"""Interfaz de línea de comandos de la agenda personal."""
from __future__ import annotations

import argparse
import sys
from datetime import date
from pathlib import Path

from . import storage
from .calendario import exportar_ics
from .gastos import formato_soles, registrar_gasto, resumen_por_categoria
from .ingresos import CATEGORIAS_INGRESO, registrar_ingreso
from .notificaciones import notificar
from .tareas import TareaNoEncontrada, completar_tarea, crear_tarea, vencida
from .validacion import limpiar_texto


def _ruta_exportacion(salida: str, forzar: bool, protegidas: list[str]) -> Path:
    ruta = Path(salida)
    if ruta.suffix.lower() != ".ics":
        raise ValueError(f"El archivo de salida debe terminar en .ics: {salida}")
    if any(ruta.resolve() == Path(p).resolve() for p in protegidas):
        raise ValueError("La salida no puede ser un archivo de datos de la agenda.")
    if ruta.exists() and not forzar:
        raise ValueError(f"{salida} ya existe. Usa --forzar para sobrescribirlo.")
    return ruta


def _escribir_ics(ruta: Path, texto: str, forzar: bool) -> None:
    """Sin --forzar se crea en modo exclusivo ('x'): si el archivo aparece entre la
    comprobación y la escritura, no se pisa. Con --forzar se reemplaza de forma atómica."""
    if forzar:
        storage.escribir_texto_atomico(ruta, texto, newline="")
        return
    try:
        with open(ruta, "x", encoding="utf-8", newline="") as f:
            f.write(texto)
    except FileExistsError:
        raise ValueError(f"{ruta} ya existe. Usa --forzar para sobrescribirlo.") from None


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="agenda-personal")
    p.add_argument("--datos", default=str(storage.RUTA_DEFECTO))
    p.add_argument("--gastos", default=str(storage.RUTA_GASTOS))
    p.add_argument("--ingresos", help="por defecto, ingresos.json junto al archivo de gastos")
    sub = p.add_subparsers(dest="cmd", required=True)

    nueva = sub.add_parser("nueva", help="crea una tarea")
    nueva.add_argument("titulo")
    nueva.add_argument("descripcion")
    nueva.add_argument("--proyecto", default="personal")
    nueva.add_argument("--limite", help="fecha límite AAAA-MM-DD")

    sub.add_parser("listar", help="lista las tareas")

    completar = sub.add_parser("completar", help="marca una tarea como hecha")
    completar.add_argument("id", type=int)

    gasto = sub.add_parser("gasto", help="registra un gasto")
    gasto.add_argument("monto", help="monto en soles, por ejemplo 12.50")
    gasto.add_argument("nota")
    gasto.add_argument("--fecha", help="AAAA-MM-DD (por defecto, hoy)")

    ingreso = sub.add_parser("ingreso", help="registra un ingreso")
    ingreso.add_argument("monto", help="monto en soles, por ejemplo 1500.00")
    ingreso.add_argument("nota")
    ingreso.add_argument("--categoria", default="otros", choices=CATEGORIAS_INGRESO)
    ingreso.add_argument("--fecha", help="AAAA-MM-DD (por defecto, hoy)")

    sub.add_parser("resumen", help="resumen del mes: tareas y gastos")

    exportar = sub.add_parser("exportar", help="exporta las tareas con fecha a .ics")
    exportar.add_argument("salida", help="archivo .ics de destino")
    exportar.add_argument("--forzar", action="store_true", help="sobrescribe la salida si ya existe")

    args = p.parse_args(argv)
    try:
        return _ejecutar(args)
    except ValueError as e:  # incluye storage.ErrorDatos
        print(f"Error: {e}", file=sys.stderr)
        return 1
    except OSError as e:  # p. ej. sin permiso de escritura o una carpeta en lugar de archivo
        destino = f" ({e.filename})" if e.filename else ""
        print(f"Error: no se pudo acceder al archivo{destino}: {e.strerror or e}", file=sys.stderr)
        return 1


def _ejecutar(args) -> int:
    tareas = storage.cargar(args.datos)

    if args.cmd == "nueva":
        t = crear_tarea(
            storage.siguiente_id(tareas), args.titulo, args.descripcion,
            args.proyecto, args.limite,
        )
        tareas.append(t)
        storage.guardar(tareas, args.datos)
        notificar(t)
        print(f"Tarea #{t.id} creada: {t.categoria} / {t.prioridad}")
    elif args.cmd == "listar":
        for t in tareas:
            marca = " [VENCIDA]" if vencida(t) else ""
            titulo = limpiar_texto(t.titulo)  # el archivo pudo editarse a mano
            print(f"#{t.id} {t.estado:<9} {t.prioridad:<8} {t.categoria:<9} {titulo}{marca}")
    elif args.cmd == "completar":
        try:
            t = completar_tarea(tareas, args.id)
        except TareaNoEncontrada as e:
            raise ValueError(f"{e} Usa 'listar' para ver los ids.") from None
        storage.guardar(tareas, args.datos)
        print(f"Tarea #{t.id} hecha")
    elif args.cmd == "gasto":
        gastos = storage.cargar_gastos(args.gastos)
        g = registrar_gasto(storage.siguiente_id(gastos), args.monto, args.nota, args.fecha)
        gastos.append(g)
        storage.guardar_gastos(gastos, args.gastos)
        print(f"Gasto #{g.id}: {formato_soles(g.monto_centimos)} ({g.categoria})")
    elif args.cmd == "ingreso":
        # Igual que la web: por defecto, ingresos.json va junto al archivo de gastos.
        ruta = args.ingresos or str(Path(args.gastos).with_name("ingresos.json"))
        ingresos = storage.cargar_ingresos(ruta)
        i = registrar_ingreso(storage.siguiente_id(ingresos), args.monto, args.categoria, args.nota, args.fecha)
        ingresos.append(i)
        storage.guardar_ingresos(ingresos, ruta)
        print(f"Ingreso #{i.id}: {formato_soles(i.monto_centimos)} ({i.categoria})")
    elif args.cmd == "resumen":
        hoy = date.today()
        pendientes = [t for t in tareas if t.estado != "hecha"]
        vencidas = [t for t in pendientes if vencida(t)]
        print(f"Tareas pendientes: {len(pendientes)} (vencidas: {len(vencidas)})")
        por_cat = resumen_por_categoria(storage.cargar_gastos(args.gastos), hoy.year, hoy.month)
        for cat, total in sorted(por_cat.items()):
            print(f"  {cat:<11} {formato_soles(total)}")
        print(f"Gasto del mes: {formato_soles(sum(por_cat.values()))}")
    elif args.cmd == "exportar":
        ruta = _ruta_exportacion(args.salida, args.forzar, [args.datos, args.gastos])
        _escribir_ics(ruta, exportar_ics(tareas), args.forzar)
        print(f"Calendario exportado en {args.salida}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
