"""Resumen local de una muestra autorizada de telemetría de Millennium."""

from collections import Counter
from datetime import date, datetime, time, timedelta, timezone
from functools import lru_cache
import json
import math
from pathlib import Path
from threading import Lock
from time import monotonic, sleep
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener


LIMA = timezone(timedelta(hours=-5))
FECHA_DESDE = date(2026, 10, 25)
FECHA_HASTA = date(2026, 11, 8)
FECHA_INICIAL = date(2026, 11, 1)
SEGUNDOS_DIA = 24 * 60 * 60
PASO = 15 * 60
CONSULTA = Lock()
_ultima_consulta = -1.0
MAPA = Path(__file__).resolve().parents[1] / "app/lima-callao.geojson"


@lru_cache(maxsize=1)
def distritos():
    mapa = json.loads(MAPA.read_text(encoding="utf-8"))
    zonas = []
    for distrito in mapa["features"]:
        contorno, *huecos = distrito["geometry"]["coordinates"]
        x, y = zip(*contorno)
        zonas.append((distrito["properties"]["id"], (min(x), max(x), min(y), max(y)), contorno, huecos))
    return zonas


def dentro(x, y, anillo):
    cruces = 0
    for (x1, y1), (x2, y2) in zip(anillo, anillo[1:]):
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
            cruces += 1
    return cruces % 2 == 1


def ubicar(x, y):
    for codigo, (xmin, xmax, ymin, ymax), contorno, huecos in distritos():
        if xmin <= x <= xmax and ymin <= y <= ymax and dentro(x, y, contorno):
            if not any(dentro(x, y, hueco) for hueco in huecos):
                return codigo
    return None


def hora_local(segundo):
    minutos = int(segundo // 60)
    return f"{minutos // 60:02d}:{minutos % 60:02d}"


class SinRedireccion(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def agregar_periodo(periodos, inicio, fin, estado):
    if inicio >= fin:
        return
    if periodos and periodos[-1]["estado"] == estado and periodos[-1]["fin"] == inicio:
        periodos[-1]["fin"] = fin
    else:
        periodos.append({"inicio": inicio, "fin": fin, "estado": estado})


def resumir_actividad(periodos):
    """Agrupa tramos de cinco minutos con el 80% de actividad clasificable."""
    salida = []
    indice = 0
    for inicio in range(0, SEGUNDOS_DIA, 300):
        fin = inicio + 300
        segundos = Counter()
        while indice < len(periodos) and periodos[indice]["inicio"] < fin:
            tramo = periodos[indice]
            segundos[tramo["estado"]] += min(fin, tramo["fin"]) - max(inicio, tramo["inicio"])
            if tramo["fin"] > fin:
                break
            indice += 1
        movimiento, detenido = segundos["movimiento"], segundos["detenido"]
        if movimiento >= 240:
            estado = "movimiento"
        elif detenido >= 240:
            estado = "detenido"
        elif movimiento + detenido >= 240:
            estado = "mixto"
        else:
            estado = "desconocido"
        agregar_periodo(salida, inicio, fin, estado)
    return salida


def recorridos_distritales(visitas):
    recorridos = []
    recorrido = []
    fin_anterior = None
    for distrito, inicio, fin, cantidad in visitas:
        fiable = distrito is not None and cantidad >= 3 and fin - inicio >= 20
        if not fiable or (fin_anterior is not None and inicio - fin_anterior > 300):
            if len(recorrido) > 1:
                recorridos.append(recorrido)
            recorrido = []
        if fiable and (not recorrido or distrito != recorrido[-1][0]):
            recorrido.append((distrito, inicio, fin))
        fin_anterior = fin
    if len(recorrido) > 1:
        recorridos.append(recorrido)
    return recorridos


def resumir(respuesta, fecha):
    inicio_dia = datetime.combine(fecha, time.min, LIMA)
    fin_dia = inicio_dia + timedelta(days=1)
    puntos = {}
    for tramo in (respuesta.get("historial") or {}).get("items", []) or []:
        for punto in tramo.get("positions") or []:
            try:
                hora = datetime.fromisoformat(punto["t"])
            except (KeyError, TypeError, ValueError):
                continue
            if hora.tzinfo is None:
                hora = hora.replace(tzinfo=LIMA)
            if inicio_dia <= hora < fin_dia:
                puntos[(hora - inicio_dia).total_seconds()] = punto

    registros_distrito = Counter()
    tiempos = []
    visitas = []
    for segundo, punto in sorted(puntos.items()):
        try:
            velocidad = float(punto["s"])
        except (TypeError, KeyError, ValueError):
            velocidad = math.nan
        tiempos.append((segundo, velocidad))
        distrito = None
        try:
            distrito = ubicar(float(punto["lng"]), float(punto["lat"]))
        except (TypeError, KeyError, ValueError):
            pass
        if distrito is not None:
            registros_distrito[distrito] += 1
        if visitas and visitas[-1][0] == distrito and segundo - visitas[-1][2] <= 300:
            visitas[-1][2] = segundo
            visitas[-1][3] += 1
        else:
            visitas.append([distrito, segundo, segundo, 1])

    periodos = []
    primer_reporte = tiempos[0][0] if tiempos else SEGUNDOS_DIA
    agregar_periodo(periodos, 0, primer_reporte, "desconocido")
    bloques = [[0.0, 0.0] for _ in range(SEGUNDOS_DIA // PASO)]
    for (inicio, v1), (fin, v2) in zip(tiempos, tiempos[1:]):
        fiable = 0 < fin - inicio <= 300 and 0 <= v1 < math.inf and 0 <= v2 < math.inf
        if not fiable or (v1 > 5) != (v2 > 5):
            agregar_periodo(periodos, inicio, fin, "desconocido")
            continue
        actividad = 0 if v1 > 5 else 1
        agregar_periodo(periodos, inicio, fin, "movimiento" if actividad == 0 else "detenido")
        while inicio < fin:
            indice = int(inicio // PASO)
            limite = min(fin, (indice + 1) * PASO)
            bloques[indice][actividad] += limite - inicio
            inicio = limite
    if tiempos:
        agregar_periodo(periodos, tiempos[-1][0], SEGUNDOS_DIA, "desconocido")

    recorridos = recorridos_distritales(visitas)
    return {
        "fecha": fecha.isoformat(),
        "distritos": [codigo for codigo, n in sorted(registros_distrito.items()) if n >= 3],
        "recorridos": [[distrito for distrito, _, _ in recorrido] for recorrido in recorridos],
        "franjas_recorrido": [
            [
                [int(origen[2] // PASO) * PASO, int(destino[1] // PASO) * PASO]
                for origen, destino in zip(recorrido, recorrido[1:])
            ]
            for recorrido in recorridos
        ],
        "periodos": resumir_actividad(periodos),
        "bloques": [
            {
                "hora": hora_local(i * PASO),
                "hasta": hora_local((i + 1) * PASO),
                "movimiento": round(movimiento / 60, 2),
                "detenido": round(detenido / 60, 2),
            }
            for i, (movimiento, detenido) in enumerate(bloques)
        ],
        "registros": len(puntos),
    }


class ErrorGPS(Exception):
    def __init__(self, mensaje, estado):
        super().__init__(mensaje)
        self.estado = estado


def consultar(unidad, clave, fecha):
    # El bloqueo también evita duplicar una consulta concurrente del mismo caso.
    with CONSULTA:
        return _consultar(unidad, clave, fecha)


@lru_cache(maxsize=128)
def _consultar(unidad, clave, fecha):
    global _ultima_consulta
    sleep(max(0, 1 - (monotonic() - _ultima_consulta)))
    _ultima_consulta = monotonic()
    inicio = datetime.combine(fecha, time.min, LIMA)
    fin = inicio + timedelta(days=1)
    consulta = urlencode({"from": inicio.isoformat(), "to": fin.isoformat(), "limit": 1})
    destino = "https://millenniumtracker.com/api/integrations/v1/code/"
    peticion = Request(f"{destino}{quote(unidad, safe='')}?{consulta}", headers={"X-API-Key": clave})
    try:
        with build_opener(SinRedireccion()).open(peticion, timeout=18) as respuesta:
            datos = json.load(respuesta)
    except HTTPError as error:
        if error.code in (401, 403):
            raise ErrorGPS("Millennium rechazó la clave de acceso.", 502) from None
        if error.code == 429:
            raise ErrorGPS("Millennium alcanzó el límite de consultas. Intenta más tarde.", 429) from None
        if error.code == 404:
            raise ErrorGPS("Millennium no encontró la unidad o el historial solicitado.", 404) from None
        raise ErrorGPS("Millennium no pudo devolver el historial.", 502) from None
    except (URLError, TimeoutError, ValueError):
        raise ErrorGPS("No se pudo consultar el GPS de Millennium. Intenta más tarde.", 502) from None
    if not isinstance(datos, dict) or datos.get("ok") is not True:
        raise ErrorGPS("Millennium no devolvió un historial válido.", 502)
    return resumir(datos, fecha)
