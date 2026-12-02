"""Revisa exactamente lo que Git tiene en el índice antes de publicar."""

from pathlib import Path
import subprocess, json

ROOT = Path(__file__).resolve().parents[1]
files = (
    subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT).decode().split("\0")
)
files = [f for f in files if f]
blocked = ("datos/", "privado/", "resultados/", "fuentes/", ".venv/")
secrets = []
p = ROOT / "privado/material.json"
if p.exists():
    for i in json.loads(p.read_text()).get("items", []):
        if "Token de seguridad" in i.get("titulo", "") and i.get("contenido"):
            secrets.append(i["contenido"].encode())
for f in files:
    assert not f.startswith(blocked), f
    assert not f.endswith((".xlsx", ".json.gz", ".sqlite", ".env")), f
    blob = subprocess.check_output(["git", "show", ":" + f], cwd=ROOT)
    assert not any(s in blob for s in secrets), f"Credencial detectada en {f}"
    if f.startswith("predicciones/"):
        import csv, io

        rows = list(csv.DictReader(io.StringIO(blob.decode())))
        assert set(rows[0]) in [
            set(["codigo_cliente", "fecha_corte", "probabilidad"]),
            set(["codigo_cliente", "n_cuota", "fecha_esperada", "probabilidad"]),
        ], f
print(
    f"OK: {len(files)} archivos versionados; sin datos brutos ni la credencial oficial."
)
