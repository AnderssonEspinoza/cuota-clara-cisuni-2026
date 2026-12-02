from pathlib import Path
import json, shutil

ROOT = Path(__file__).resolve().parents[1]
m = json.loads((ROOT / "resultados/metricas.json").read_text())
lines = [
    "# Resultados retrospectivos",
    "",
    "Estas métricas corresponden a validaciones históricas internas; no a los pagos de noviembre. La selección de modelo comparte este holdout, sin test independiente.",
    "",
    "| Tarea | Corte validación | Casos | Atrasos | Recall sólo pagos | Recall pagos + GPS | Elegido |",
    "|---|---|---:|---:|---:|---:|---|",
]
for task in ["contrato", "cuota"]:
    r = m[task]
    lines.append(
        f"| {task} | {r['corte_validacion']} | {r['pagos']['n']} | {r['pagos']['positivos']} | {r['pagos']['recall20']:.1%} | {r['pagos_gps']['recall20']:.1%} | {r['modelo_elegido']} |"
    )
lines += ["", "## Conteos y criterio", ""]
for task in ["contrato", "cuota"]:
    r = m[task]
    lines.append(
        f"- {task}: {r['predicciones']} predicciones; {r['top20_alertas']} casos en el top 20% (redondeo hacia arriba); {r['gps_muestra_disponible_prediccion']} predicciones con muestra GPS disponible. El modelo seleccionado puede usar sólo pagos."
    )
lines += [
    "",
    "## Interpretación",
    "",
    "Un incremento de recall sólo vale para esta validación, no prueba una mejora general del GPS. Si el GPS no mejora la tarea por cuota, se conserva el modelo de pagos. Las muestras de seis horas pueden no capturar cambios semanales; no se concluye que toda la telemetría sea inútil.",
    "",
    "Las etiquetas de entrenamiento ya eran observables al corte de validación. La primera tarea valida al 11 oct; la segunda al 18 oct, con seguimiento maduro hasta el 1 nov. Los dos archivos finales conservan las claves, las columnas y el orden exactos de sus plantillas.",
    "",
    "## Límites",
    "",
] + [f"- {x}" for x in m["limitaciones"]]
(ROOT / "docs/RESULTADOS.md").write_text("\n".join(lines) + "\n")
for file in ["metricas.json", "verificacion.json", "hallazgo.json"]:
    if (ROOT / "resultados" / file).exists():
        shutil.copyfile(ROOT / "resultados" / file, ROOT / "entrega" / file)
print("Resumen y evidencia agregada actualizados")
