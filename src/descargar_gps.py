"""Descarga autorizada, con cache, sin imprimir credenciales ni coordenadas."""

import concurrent.futures as cf, requests, pathlib, json, gzip, time, threading, argparse, os
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]
LOCK = threading.Lock()
LAST = 0


def main():
    global LAST
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--interval", type=float, default=0.5)
    ap.add_argument(
        "--dates",
        nargs="+",
        default=[
            "2026-09-20",
            "2026-10-04",
            "2026-10-11",
            "2026-10-18",
            "2026-11-01",
            "2026-11-08",
        ],
    )
    args = ap.parse_args()
    key = os.environ.get("MILLENNIUM_API_KEY")
    if not key:
        material = json.loads((ROOT / "privado/material.json").read_text())
        key = next(
            i["contenido"]
            for i in material["items"]
            if "Token de seguridad" in i["titulo"]
        )
    df = pd.read_excel(ROOT / "datos/millennium-cuotas-y-pagos-1nov.xlsx").iloc[:, :10]
    codes = sorted(df.iloc[:, 1].dropna().unique())
    dates = args.dates
    cache = ROOT / "datos/gps_cache"
    cache.mkdir(exist_ok=True)

    def get(task):
        global LAST
        code, date = task
        p = cache / f"{code}_{date}.json.gz"
        if p.exists():
            return "cache"
        # Reutiliza la respuesta de prueba, no repite consultas.
        if (
            code == "LRMFIB2429"
            and date == "2026-11-08"
            and (ROOT / "privado/muestra_nueva.json").exists()
        ):
            with gzip.open(p, "wt") as f:
                f.write((ROOT / "privado/muestra_nueva.json").read_text())
            return "cache"
        for retry in range(3):
            with LOCK:
                wait = max(0, args.interval - (time.monotonic() - LAST))
                if wait:
                    time.sleep(wait)
                LAST = time.monotonic()
            try:
                r = requests.get(
                    "https://millenniumtracker.com/api/integrations/v1/code/" + code,
                    headers={"X-API-Key": key},
                    params={
                        "from": date + "T12:00:00-05:00",
                        "to": date + "T18:00:00-05:00",
                        "limit": 1,
                    },
                    timeout=(15, 90),
                )
                if r.status_code == 429:
                    time.sleep(
                        min(90, max(10, int(r.headers.get("Retry-After", "60"))))
                    )
                    continue
                if r.ok and r.json().get("ok"):
                    tmp = p.with_suffix(".tmp")
                    with gzip.open(tmp, "wb") as f:
                        f.write(r.content)
                    tmp.replace(p)
                    return "ok"
                if r.status_code in [401, 403]:
                    return str(r.status_code)
            except requests.RequestException:
                pass
            time.sleep(2 * (retry + 1))
        return "error"

    tasks = [(c, d) for d in dates for c in codes]
    counts = {}
    started = time.time()
    print("Consultas previstas", len(tasks), flush=True)
    with cf.ThreadPoolExecutor(max_workers=args.workers) as ex:
        for n, result in enumerate(ex.map(get, tasks), 1):
            counts[result] = counts.get(result, 0) + 1
            if n % 50 == 0 or n == len(tasks):
                print(
                    n,
                    len(tasks),
                    counts,
                    "min",
                    round((time.time() - started) / 60, 1),
                    flush=True,
                )
    (ROOT / "privado/descarga_resumen.json").write_text(json.dumps(counts, indent=2))


if __name__ == "__main__":
    main()
