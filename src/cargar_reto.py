"""Prepara el panel local con el Excel y las predicciones de la entrega."""

import argparse
import json
import math

import pandas as pd

from modelo import (
    ROOT, Features, agrupar_cuotas, cohorte_cuotas, crear_alerta,
    entrenar_por_pagos, load, predecir_plantilla,
)


def predicciones(entrada, tipo, claves, regenerar):
    plantilla = pd.read_csv(entrada, dtype={"codigo_cliente": str})
    columnas = [*claves, "probabilidad"]
    if (
        list(plantilla) != columnas
        or len(plantilla) != {"contrato": 492, "cuota": 702}[tipo]
        or plantilla[claves].isna().any().any()
        or plantilla.duplicated(claves[:-1] if tipo == "cuota" else claves[:1]).any()
    ):
        raise ValueError(f"Se esperaba la plantilla oficial de {tipo}.")
    if regenerar:
        return plantilla
    entrega = pd.read_csv(
        ROOT / "predicciones" / f"predicciones_{tipo}.csv",
        dtype={"codigo_cliente": str},
    )
    if (
        list(plantilla) != columnas
        or list(entrega) != columnas
        or not plantilla[claves].equals(entrega[claves])
        or not entrega.probabilidad.between(0, 1).all()
    ):
        raise ValueError(f"La plantilla de {tipo} no coincide con la entrega.")
    return entrega


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("excel")
    parser.add_argument("plantilla_contrato")
    parser.add_argument("plantilla_cuota")
    parser.add_argument("--regenerar-contratos", action="store_true")
    parser.add_argument("--regenerar-cuotas", action="store_true")
    args = parser.parse_args()

    contratos = predicciones(args.plantilla_contrato, "contrato", ["codigo_cliente", "fecha_corte"], args.regenerar_contratos)
    cuotas = predicciones(args.plantilla_cuota, "cuota", ["codigo_cliente", "n_cuota", "fecha_esperada"], args.regenerar_cuotas)
    if not contratos.fecha_corte.eq("2026-11-01").all():
        raise ValueError("Se esperaba el corte de contratos del 1 de noviembre.")
    historial = load(args.excel)
    codigos_contrato = set(contratos.codigo_cliente)
    if not codigos_contrato.issubset(historial.cliente):
        raise ValueError("El Excel no contiene todos los contratos de la plantilla.")
    elegibles = cohorte_cuotas(historial, "2026-11-01")
    claves_excel = set(zip(elegibles.cliente, elegibles.cuota, elegibles.vence))
    claves_cuotas = set(zip(cuotas.codigo_cliente, cuotas.n_cuota, pd.to_datetime(cuotas.fecha_esperada)))
    if (
        claves_excel != claves_cuotas
        or not cuotas.groupby("codigo_cliente").size().eq(2).all()
        or not set(cuotas.codigo_cliente).issubset(codigos_contrato)
    ):
        raise ValueError("La plantilla de cuotas no coincide con la cohorte elegible del Excel.")

    metricas = json.loads((ROOT / "entrega/metricas.json").read_text(encoding="utf-8"))
    features = Features(historial, con_gps=False)
    tablas = {"contrato": contratos, "cuota": cuotas}
    for tipo, regenerar in [("contrato", args.regenerar_contratos), ("cuota", args.regenerar_cuotas)]:
        if not regenerar:
            continue
        modelo, reporte = entrenar_por_pagos(historial, features, tipo)
        tabla, _ = predecir_plantilla(tablas[tipo], features, modelo, tipo)
        if not tabla.probabilidad.between(0, 1).all():
            raise ValueError(f"El modelo generó probabilidades de {tipo} inválidas.")
        metricas[tipo] = dict(
            reporte, predicciones=len(tabla), top20_alertas=math.ceil(len(tabla) * 0.2),
        )
        ruta = ROOT / "predicciones" / f"predicciones_{tipo}.csv"
        temporal = ruta.with_suffix(".tmp")
        tabla.to_csv(temporal, index=False, float_format="%.8f", lineterminator="\n")
        temporal.replace(ruta)
        tablas[tipo] = tabla
    contratos, cuotas = tablas["contrato"], tablas["cuota"]
    cuotas_por_cliente = agrupar_cuotas(cuotas)
    contratos = contratos.sort_values(["probabilidad", "codigo_cliente"], ascending=[False, True])
    alertas = []
    for i, contrato in enumerate(contratos.itertuples(index=False)):
        cliente = contrato.codigo_cliente
        alerta = crear_alerta(
            cliente, contrato.probabilidad, i < metricas["contrato"]["top20_alertas"],
            features.one(cliente, contrato.fecha_corte),
        )
        alerta["cuotas"] = cuotas_por_cliente.get(cliente, [])
        alertas.append(alerta)

    destino = ROOT / "resultados"
    destino.mkdir(exist_ok=True)
    unidades = historial.dropna(subset=["unidad"]).groupby("cliente").unidad.first()
    unidades = {
        cliente: str(unidad)
        for cliente, unidad in unidades.items()
        if cliente in codigos_contrato
    }
    for nombre, datos in [("metricas", metricas), ("unidades_gps", unidades), ("alertas", alertas)]:
        ruta = destino / f"{nombre}.json"
        temporal = ruta.with_suffix(".tmp")
        temporal.write_text(json.dumps(datos, ensure_ascii=False, allow_nan=False), encoding="utf-8")
        temporal.replace(ruta)
    print(f"Datos preparados para el panel local: {len(alertas)} contratos y {len(cuotas)} cuotas.")


if __name__ == "__main__":
    main()
