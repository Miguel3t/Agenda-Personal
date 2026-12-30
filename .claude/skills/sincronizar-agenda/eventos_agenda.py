#!/usr/bin/env python3
"""Apoyo de la skill /sincronizar-agenda. Se ejecuta desde la raíz del proyecto.

  comparar GOOGLE.json --desde AAAA-MM-DD --hasta AAAA-MM-DD   solo lee; imprime el plan en JSON
  importar EVENTOS.json                                        crea esos eventos en la Agenda Personal

Los eventos llegan en archivos, no como argumentos: un título escrito por otra persona
nunca pasa por la terminal. Nada se modifica ni se borra: solo se añaden eventos.
"""
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from datetime import date, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from agenda_personal import storage  # noqa: E402
from agenda_personal.eventos import FORMATO_FECHA_HORA, crear_evento  # noqa: E402


def _leer_lista(ruta: str) -> list[dict]:
    datos = json.loads(Path(ruta).read_text(encoding="utf-8-sig"))
    if not isinstance(datos, list) or not all(isinstance(d, dict) for d in datos):
        raise ValueError(f"{ruta} debe contener una lista de eventos.")
    return datos


def hora_local(texto: str, zona=None) -> str:
    """Hora de Google (con Z o desfase) en la zona del equipo, con el formato de la aplicación."""
    valor = datetime.fromisoformat(texto.replace("Z", "+00:00"))
    if valor.tzinfo is not None:
        valor = valor.astimezone(zona)
    return valor.strftime(FORMATO_FECHA_HORA)


def _titulo(evento: dict) -> str:
    return " ".join(evento["titulo"].split()).casefold()


def _clave(evento: dict) -> tuple:
    return _titulo(evento), evento["inicio"], evento["fin"]


def _resumen(evento: dict) -> dict:
    return {c: evento[c] for c in ("titulo", "inicio", "fin", "lugar")}


def _convertir(g: dict, zona) -> dict:
    """Evento de Google con los campos de la agenda. ValueError si la aplicación no lo admite."""
    inicio, fin = g.get("start") or {}, g.get("end") or {}
    if not inicio.get("dateTime") or not fin.get("dateTime"):
        raise ValueError("es de todo el día y la agenda solo admite eventos con hora")
    e = crear_evento(0, g.get("summary") or "(sin título)", hora_local(inicio["dateTime"], zona),
                     hora_local(fin["dateTime"], zona), g.get("location") or "")
    return _resumen(asdict(e))


def comparar(google: list[dict], agenda: list[dict], desde: str, hasta: str, zona=None) -> dict:
    """Plan de sincronización de los eventos que empiezan entre 'desde' y 'hasta', ambos incluidos."""
    plan = {"iguales": [], "crear_en_agenda": [], "crear_en_google": [], "diferencias": [], "omitidos": []}

    pendientes = []
    for g in google:
        if g.get("status") == "cancelled":
            continue
        try:
            e = _convertir(g, zona)
        except ValueError as error:
            plan["omitidos"].append({"titulo": g.get("summary") or "(sin título)", "motivo": str(error)})
            continue
        if desde <= e["inicio"][:10] <= hasta:
            pendientes.append(e)
    locales = [e for e in agenda if desde <= e["inicio"][:10] <= hasta]

    # Primero las coincidencias exactas; después, el mismo título el mismo día con otra hora.
    for iguales in (_clave, lambda e: (_titulo(e), e["inicio"][:10])):
        restantes = []
        for g in pendientes:
            local = next((e for e in locales if iguales(e) == iguales(g)), None)
            if local is None:
                restantes.append(g)
                continue
            locales.remove(local)
            if _clave(local) == _clave(g) and local["estado"] == "confirmado":
                plan["iguales"].append(_resumen(g))
            else:
                plan["diferencias"].append({
                    "google": _resumen(g),
                    "agenda": {"id": local["id"], "estado": local["estado"], **_resumen(local)},
                })
        pendientes = restantes

    plan["crear_en_agenda"] = pendientes
    plan["crear_en_google"] = [{"id": e["id"], **_resumen(e)} for e in locales if e["estado"] == "confirmado"]
    return plan


def importar(nuevos: list[dict], ruta=storage.RUTA_EVENTOS) -> list:
    """Añade los eventos que no existan ya. Si uno no es válido, no guarda ninguno."""
    eventos = storage.cargar_eventos(ruta)
    existentes = {_clave(asdict(e)) for e in eventos}
    creados = []
    for n in nuevos:
        e = crear_evento(storage.siguiente_id(eventos), n.get("titulo"), n.get("inicio"), n.get("fin"),
                         n.get("lugar") or "")
        if _clave(asdict(e)) in existentes:
            continue
        existentes.add(_clave(asdict(e)))
        eventos.append(e)
        creados.append(e)
    if creados:
        storage.guardar_eventos(eventos, ruta)
    return creados


def _fecha(texto: str) -> str:
    return date.fromisoformat(texto).isoformat()


def main(argv=None) -> int:
    for flujo in (sys.stdout, sys.stderr):
        if hasattr(flujo, "reconfigure"):
            flujo.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description="Compara la Agenda Personal con Google Calendar.")
    sub = p.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("comparar", help="muestra qué falta en cada lado (solo lee)")
    c.add_argument("archivo")
    c.add_argument("--desde", type=_fecha, required=True)
    c.add_argument("--hasta", type=_fecha, required=True)
    i = sub.add_parser("importar", help="crea en la Agenda Personal los eventos del archivo")
    i.add_argument("archivo")
    args = p.parse_args(argv)
    try:
        datos = _leer_lista(args.archivo)
        if args.cmd == "comparar":
            if args.hasta < args.desde:
                raise ValueError("--hasta no puede ser anterior a --desde.")
            agenda = [asdict(e) for e in storage.cargar_eventos()]
            print(json.dumps(comparar(datos, agenda, args.desde, args.hasta), ensure_ascii=False, indent=2))
        else:
            creados = importar(datos)
            for e in creados:
                print(f"Evento #{e.id}: {e.titulo} ({e.inicio} a {e.fin})")
            print(f"Creados: {len(creados)}. Ya existían: {len(datos) - len(creados)}.")
    except (ValueError, OSError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
