"""Servidor local: nunca expone el Excel, cache GPS o credenciales."""

from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from threading import Lock
import argparse, json, mimetypes, math, datetime, os

from gps_local import ErrorGPS, FECHA_DESDE, FECHA_HASTA, FECHA_INICIAL, consultar

ROOT = Path(__file__).resolve().parents[1]
REVISION = Lock()


def archivo_revisiones(demo, por_cuota=False):
    nombre = "revisiones_cuotas" if por_cuota else "revisiones"
    return ROOT / "privado" / (nombre + ("_demo" if demo else "") + ".json")


def leer_revisiones(ruta):
    return json.loads(ruta.read_text(encoding="utf-8")) if ruta.is_file() else {}


def clave_cuota(cliente, cuota):
    return f"{cliente}/{cuota['n_cuota']}/{cuota['fecha_esperada']}"


def incorporar_revisiones(datos, demo):
    contratos = leer_revisiones(archivo_revisiones(demo))
    cuotas = leer_revisiones(archivo_revisiones(demo, por_cuota=True))
    for caso in datos["alertas"]:
        cliente = caso["codigo_cliente"]
        if cliente in contratos:
            caso["estado"] = contratos[cliente]["estado"]
        for cuota in caso.get("cuotas", []):
            cuota["revisada"] = clave_cuota(cliente, cuota) in cuotas
    return datos


def contexto(demo=False):
    if not demo and (ROOT / "resultados/alertas.json").exists():
        return incorporar_revisiones({
            "modo": "Datos locales del reto",
            "metricas": json.loads((ROOT / "resultados/metricas.json").read_text(encoding="utf-8")),
            "alertas": json.loads((ROOT / "resultados/alertas.json").read_text(encoding="utf-8")),
            "gps_rango": {
                "desde": FECHA_DESDE.isoformat(),
                "hasta": FECHA_HASTA.isoformat(),
                "inicial": FECHA_INICIAL.isoformat(),
            },
        }, False)
    p = ROOT / "app/demo.json"
    if not p.exists():
        return {"modo": "Demo sintética", "metricas": {}, "alertas": []}
    datos = dict(json.loads(p.read_text(encoding="utf-8")), modo="Demo sintética")
    for i, caso in enumerate(datos["alertas"]):
        caso["cuotas"] = [
            {
                "n_cuota": 8 + i + semana,
                "fecha_esperada": f"2026-11-{2 + i % 7 + semana * 7:02d}",
                "probabilidad": round(caso["probabilidad"] * (0.9 + 0.1 * semana), 3),
            }
            for semana in range(2)
        ]
    return incorporar_revisiones(datos, True)


def planificar(data, capacity, client=None, cuota=None):
    """Agente acotado: consultar modelo -> seleccionar -> proponer.
    La política operativa es determinista. No es un agente conversacional con LLM.
    """
    cases = data["alertas"]
    k = max(1, math.ceil(len(cases) * capacity / 100))
    selected = sorted(cases, key=lambda c: (-c["probabilidad"], c["codigo_cliente"]))[
        :k
    ]
    if client:
        selected = [c for c in cases if c["codigo_cliente"] == client]
    actions = []
    for c in selected:
        actions.append(
            {
                "codigo_cliente": c["codigo_cliente"],
                "motivo": c["motivo"],
                "accion": c["accion"],
                "mensaje_borrador": (
                    f"Hola, te contactamos para confirmar tu cuota con vencimiento el "
                    f"{datetime.date.fromisoformat(cuota['fecha_esperada']):%d/%m/%Y}. "
                    "¿Necesitas revisar la fecha o conversar sobre una alternativa de pago?"
                    if cuota else
                    "Hola, te contactamos para confirmar tu próxima cuota. ¿Necesitas revisar la fecha o conversar sobre una alternativa de pago?"
                ),
                "requiere_revision_humana": True,
            }
        )
    return {
        "objetivo": f"Priorizar con capacidad del {capacity}%",
        "traza": [
            {
                "herramienta": "consultar_predicciones",
                "resultado": f"{len(cases)} contratos disponibles",
            },
            {
                "herramienta": "priorizar_por_riesgo",
                "resultado": f"{len(selected)} casos seleccionados",
            },
            {
                "herramienta": "proponer_gestion",
                "resultado": "Borradores preparados; requieren aprobación humana",
            },
        ],
        "acciones": actions,
    }


def buscar_cuota(datos, solicitud):
    for caso in datos["alertas"]:
        if caso["codigo_cliente"] == solicitud.get("cliente"):
            return next((
                cuota for cuota in caso.get("cuotas", [])
                if cuota["n_cuota"] == solicitud.get("cuota")
                and cuota["fecha_esperada"] == solicitud.get("vencimiento")
            ), None)
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--demo", action="store_true")
    args = ap.parse_args()

    class Handler(BaseHTTPRequestHandler):
        def send(self, obj, status=200):
            body = json.dumps(obj, ensure_ascii=False).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            path = self.path.split("?")[0]
            if path == "/api/contexto":
                return self.send(contexto(args.demo))
            allowed = {
                "/": "index.html",
                "/index.html": "index.html",
                "/estilo.css": "estilo.css",
                "/app.js": "app.js",
                "/cuotas.js": "cuotas.js",
                "/lima-callao.geojson": "lima-callao.geojson",
            }
            if path not in allowed:
                return self.send({"error": "Ruta no disponible"}, 404)
            p = ROOT / "app" / allowed[path]
            if not p.exists():
                return self.send({"error": "Archivo no encontrado"}, 404)
            body = p.read_bytes()
            self.send_response(200)
            self.send_header(
                "Content-Type",
                "application/geo+json" if p.suffix == ".geojson" else (mimetypes.guess_type(str(p))[0] or "text/plain"),
            )
            self.send_header("Content-Length", str(len(body)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self):
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if length > 4096:
                    return self.send({"error": "Solicitud demasiado grande"}, 413)
                data = json.loads(self.rfile.read(length))
                if self.path == "/api/gps":
                    if args.demo:
                        return self.send({"error": "GPS disponible en el panel local del reto."}, 404)
                    origin = self.headers.get("Origin")
                    if origin and origin != f"http://127.0.0.1:{args.port}":
                        return self.send({"error": "Consulta disponible desde el panel local."}, 403)
                    archivo = ROOT / "resultados/unidades_gps.json"
                    clave = os.environ.get("MILLENNIUM_API_KEY")
                    if not clave or not archivo.is_file():
                        return self.send({"error": "Falta configurar el acceso local a Millennium."}, 503)
                    unidades = json.loads(archivo.read_text(encoding="utf-8"))
                    cliente = data.get("cliente")
                    unidad = unidades.get(cliente) if isinstance(cliente, str) else None
                    if not unidad:
                        return self.send({"error": "Este contrato no tiene una unidad GPS disponible."}, 404)
                    try:
                        fecha = datetime.date.fromisoformat(data.get("fecha", FECHA_INICIAL.isoformat()))
                    except (TypeError, ValueError):
                        return self.send({"error": "Selecciona una fecha válida."}, 400)
                    if not FECHA_DESDE <= fecha <= FECHA_HASTA:
                        return self.send({"error": "La fecha está fuera del periodo GPS del reto."}, 400)
                    try:
                        return self.send(consultar(unidad, clave, fecha))
                    except ErrorGPS as error:
                        return self.send({"error": str(error)}, error.estado)
                if self.path == "/api/plan":
                    capacity = int(data.get("capacidad", 20))
                    if capacity not in [10, 20, 30]:
                        return self.send(
                            {"error": "Capacidad debe ser 10, 20 o 30"}, 400
                        )
                    datos = contexto(args.demo)
                    cuota = buscar_cuota(datos, data) if "cuota" in data else None
                    if "cuota" in data and cuota is None:
                        return self.send({"error": "Cuota no encontrada."}, 404)
                    return self.send(planificar(datos, capacity, data.get("cliente"), cuota))
                if self.path == "/api/revisar":
                    client = data.get("cliente")
                    datos = contexto(args.demo)
                    if not any(c["codigo_cliente"] == client for c in datos["alertas"]):
                        return self.send({"error": "Contrato no encontrado"}, 404)
                    cuota = buscar_cuota(datos, data) if "cuota" in data else None
                    if "cuota" in data and cuota is None:
                        return self.send({"error": "Cuota no encontrada."}, 404)
                    ruta = archivo_revisiones(args.demo, por_cuota=cuota is not None)
                    with REVISION:
                        ruta.parent.mkdir(exist_ok=True)
                        current = leer_revisiones(ruta)
                        current[clave_cuota(client, cuota) if cuota else client] = {
                            "estado": "Revisada" if cuota else "Revisado",
                            "fecha": datetime.datetime.now().isoformat(),
                            "envio_externo": False,
                        }
                        temporal = ruta.with_suffix(".tmp")
                        temporal.write_text(json.dumps(current, indent=2), encoding="utf-8")
                        temporal.replace(ruta)
                    return self.send(
                        {
                            "ok": True,
                            "mensaje": "Revisión registrada localmente. No se envió ningún mensaje.",
                        }
                    )
                return self.send({"error": "Ruta no disponible"}, 404)
            except (ValueError, TypeError, json.JSONDecodeError):
                return self.send({"error": "Solicitud inválida"}, 400)

        def log_message(self, *args):
            pass

    print(
        f"Cuota Clara: http://127.0.0.1:{args.port} | "
        + ("demo sintética" if args.demo else "datos locales"),
        flush=True,
    )
    ThreadingHTTPServer(("127.0.0.1", args.port), Handler).serve_forever()


if __name__ == "__main__":
    main()
