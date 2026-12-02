"""Servidor local: nunca expone el Excel, cache GPS o credenciales."""

from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
import argparse, json, mimetypes, math, datetime

ROOT = Path(__file__).resolve().parents[1]


def contexto(demo=False):
    if not demo and (ROOT / "resultados/alertas.json").exists():
        return {
            "modo": "Datos locales del reto",
            "metricas": json.loads((ROOT / "resultados/metricas.json").read_text()),
            "alertas": json.loads((ROOT / "resultados/alertas.json").read_text()),
        }
    p = ROOT / "app/demo.json"
    if not p.exists():
        return {"modo": "Demo sintética", "metricas": {}, "alertas": []}
    return dict(json.loads(p.read_text()), modo="Demo sintética")


def planificar(data, capacity, client=None):
    """Agente acotado: consultar modelo -> seleccionar -> comprobar señal -> proponer.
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
                "revisar_senal": c.get("gps_cobertura") is None
                or c["gps_cobertura"] < 0.5,
                "mensaje_borrador": "Hola, te contactamos para confirmar tu próxima cuota. ¿Necesitas revisar la fecha o conversar sobre una alternativa de pago?",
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
                "herramienta": "verificar_calidad_gps",
                "resultado": f"{sum(a['revisar_senal'] for a in actions)} casos requieren revisar señal",
            },
            {
                "herramienta": "proponer_gestion",
                "resultado": "Borradores preparados; requieren aprobación humana",
            },
        ],
        "acciones": actions,
    }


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
            }
            if path not in allowed:
                return self.send({"error": "Ruta no disponible"}, 404)
            p = ROOT / "app" / allowed[path]
            if not p.exists():
                return self.send({"error": "Archivo no encontrado"}, 404)
            body = p.read_bytes()
            self.send_response(200)
            self.send_header(
                "Content-Type", mimetypes.guess_type(str(p))[0] or "text/plain"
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
                if self.path == "/api/plan":
                    capacity = int(data.get("capacidad", 20))
                    if capacity not in [10, 20, 30]:
                        return self.send(
                            {"error": "Capacidad debe ser 10, 20 o 30"}, 400
                        )
                    return self.send(
                        planificar(contexto(args.demo), capacity, data.get("cliente"))
                    )
                if self.path == "/api/revisar":
                    client = data.get("cliente")
                    known = {
                        c["codigo_cliente"] for c in contexto(args.demo)["alertas"]
                    }
                    if client not in known:
                        return self.send({"error": "Contrato no encontrado"}, 404)
                    p = (
                        ROOT / "privado/revisiones_demo.json"
                        if args.demo
                        else ROOT / "privado/revisiones.json"
                    )
                    p.parent.mkdir(exist_ok=True)
                    current = json.loads(p.read_text()) if p.exists() else {}
                    current[client] = {
                        "estado": "Revisado",
                        "fecha": datetime.datetime.now().isoformat(),
                        "envio_externo": False,
                    }
                    p.write_text(json.dumps(current, indent=2))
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
