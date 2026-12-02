"""Validación temporal purgada, pagos observables al corte y GPS agregado sin ubicación."""

from pathlib import Path
import json, gzip, math, hashlib, warnings, datetime
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.pipeline import make_pipeline
from sklearn.impute import SimpleImputer
from sklearn.metrics import average_precision_score, brier_score_loss

ROOT = Path(__file__).resolve().parents[1]
SNAPSHOT = pd.Timestamp("2026-11-02")  # límite exclusivo del Excel
COLUMNS = [
    "cliente",
    "unidad",
    "cuota",
    "vence",
    "n_pagos",
    "primero",
    "completo",
    "d_primer",
    "d_atraso",
    "comentario",
]
GPS_COLS = [
    "gps_cobertura",
    "gps_puntos",
    "gps_fraccion_movimiento",
    "gps_velocidad_media",
    "gps_velocidad_p90",
    "gps_km_observados",
    "gps_horas_observadas",
    "gps_max_silencio_h",
    "gps_senal_media",
    "gps_encendido",
    "gps_sin_muestra",
]
PAY_COLS = [
    "hist_cuotas",
    "hist_completadas",
    "hist_tasa_atraso7",
    "hist_tasa_atraso1",
    "hist_atraso_medio",
    "hist_atraso_max",
    "hist_atraso_ultima",
    "hist_pendientes",
    "hist_pendientes7",
    "hist_dias_sin_completar",
    "hist_parciales",
    "hist_ultimas3_atraso",
    "hist_edad_cuota",
    "hist_refinanciadas",
    "cuota_horizonte",
    "cuota_dia_semana",
    "cuota_adelantada",
    "cuota_numero",
]


def load():
    df = pd.read_excel(ROOT / "datos/millennium-cuotas-y-pagos-1nov.xlsx").iloc[:, :10]
    df.columns = COLUMNS
    df = df.dropna(subset=["cliente", "vence"]).copy()
    for c in ["vence", "primero", "completo"]:
        df[c] = pd.to_datetime(df[c], errors="coerce")
    df["comentario"] = df.comentario.fillna("")
    return df


def gps_features(code, day):
    # La muestra es domingo de 12 a 18 h America/Lima. Nunca inferimos días enteros.
    p = ROOT / "datos/gps_cache" / f"{code}_{day}.json.gz"
    f = {k: np.nan for k in GPS_COLS}
    f["gps_sin_muestra"] = 1
    if not p.exists():
        return f
    cached = ROOT / "datos/gps_features" / f"{code}_{day}.json"
    if cached.exists():
        return json.loads(cached.read_text())
    with gzip.open(p, "rt") as fp:
        j = json.load(fp)
    start = datetime.datetime.fromisoformat(day + " 12:00")
    end = datetime.datetime.fromisoformat(day + " 18:00")
    pts = []
    for item in (j.get("historial") or {}).get("items", []) or []:
        for x in item.get("positions") or []:
            try:
                t = datetime.datetime.fromisoformat(str(x.get("t")))
            except (ValueError, TypeError):
                continue
            if start <= t < end:
                sens = x.get("sensores", {})
                sv = str(sens.get("Potencia Señal", "")).split(" ")[0]
                try:
                    signal = float(sv)
                except ValueError:
                    signal = np.nan
                try:
                    speed = float(x.get("s", 0))
                except (ValueError, TypeError):
                    speed = np.nan
                pts.append(
                    (
                        str(x.get("id", t)),
                        t,
                        speed,
                        signal,
                        sens.get("Encendido") == "ON",
                    )
                )
    if not pts:
        cached.parent.mkdir(exist_ok=True)
        cached.write_text(json.dumps(f))
        return f
    a = (
        pd.DataFrame(pts, columns=["id", "t", "s", "signal", "on"])
        .drop_duplicates("id")
        .sort_values("t")
    )
    a = a.drop_duplicates("t")
    gaps = a.t.diff().dt.total_seconds()
    valid = (gaps > 0) & (gaps <= 300)
    # Integración sólo sobre pares con <=5 min; jamás puenteamos silencios.
    km = ((a.s + a.s.shift(1)) / 2 * gaps / 3600).where(valid).sum(min_count=1)
    coverage = a.t.dt.floor("15min").nunique() / 24
    allgaps = pd.concat(
        [
            gaps,
            pd.Series(
                [
                    (a.t.iloc[0] - pd.Timestamp(day + " 12:00")).total_seconds(),
                    (pd.Timestamp(day + " 18:00") - a.t.iloc[-1]).total_seconds(),
                ]
            ),
        ]
    )
    f.update(
        gps_cobertura=coverage,
        gps_puntos=len(a),
        gps_fraccion_movimiento=(a.s > 5).mean(),
        gps_velocidad_media=a.s.mean(),
        gps_velocidad_p90=a.s.quantile(0.9),
        gps_km_observados=km,
        gps_horas_observadas=gaps.where(valid).sum() / 3600,
        gps_max_silencio_h=allgaps.max() / 3600,
        gps_senal_media=a.signal.mean(),
        gps_encendido=a.on.mean(),
        gps_sin_muestra=0,
    )
    cached.parent.mkdir(exist_ok=True)
    cached.write_text(
        json.dumps(
            {
                k: float(v) if isinstance(v, (np.integer, np.floating)) else v
                for k, v in f.items()
            }
        )
    )
    return f


class Features:
    def __init__(self, df):
        self.df = df
        self.groups = dict(tuple(df.groupby("cliente")))
        self.cache = {}
        self.gcache = {}

    def one(self, client, cut, due=None, quota=None):
        cut = pd.Timestamp(cut).normalize()
        gpslimit = cut + pd.Timedelta(days=1)
        limit = min(gpslimit, SNAPSHOT)  # pagos congelados al cierre real del Excel
        if due is not None:
            limit = min(limit, pd.Timestamp(due).normalize())
            gpslimit = min(gpslimit, pd.Timestamp(due).normalize())
        key = (client, str(limit))
        if key not in self.cache:
            g = self.groups[client].sort_values("vence")
            h = g[g.vence < limit].copy()
            complete = h.completo.notna() & (h.completo < limit)
            # Refi sólo se conoce si el pago siguiente ya estaba completo al corte.
            nextpaid = g.completo.shift(-1).reindex(h.index)
            refi = (
                h.comentario.eq("Refinanciada") & nextpaid.notna() & (nextpaid < limit)
            )
            pending = ~complete & ~refi
            observed = (
                (limit - pd.Timedelta(seconds=1)).normalize() - h.vence
            ).dt.days.clip(lower=0)
            delay = (
                (h.completo - h.vence)
                .dt.days.where(complete, observed)
                .where(~refi, 0)
                .clip(lower=0)
            )
            paid_delay = delay[complete | refi]
            mature = h.vence + pd.Timedelta(days=7) < limit
            n = len(h)
            recent = delay.tail(3)
            out = dict(
                hist_cuotas=n,
                hist_completadas=int(complete.sum()),
                hist_tasa_atraso7=(
                    float((delay[mature] >= 7).mean()) if mature.any() else np.nan
                ),
                hist_tasa_atraso1=float((delay >= 1).mean()) if n else np.nan,
                hist_atraso_medio=delay.mean(),
                hist_atraso_max=delay.max(),
                hist_atraso_ultima=delay.iloc[-1] if n else np.nan,
                hist_pendientes=int(pending.sum()),
                hist_pendientes7=int((pending & (observed >= 7)).sum()),
                hist_dias_sin_completar=(
                    (limit - h.loc[complete, "completo"].max()).days
                    if complete.any()
                    else np.nan
                ),
                hist_parciales=int(
                    (pending & h.primero.notna() & (h.primero < limit)).sum()
                ),
                hist_ultimas3_atraso=recent.mean(),
                hist_edad_cuota=float(h.cuota.max()) if n else np.nan,
                hist_refinanciadas=int(refi.sum()),
            )
            self.cache[key] = out
        out = self.cache[key].copy()
        out.update(
            cuota_horizonte=(
                (pd.Timestamp(due) - min(cut, SNAPSHOT - pd.Timedelta(days=1))).days
                if due is not None
                else 7
            ),
            cuota_dia_semana=pd.Timestamp(due).dayofweek if due is not None else -1,
            cuota_adelantada=0,
            cuota_numero=quota if quota is not None else np.nan,
        )
        if due is not None:
            current = self.groups[client]
            current = current[
                (current.vence == pd.Timestamp(due)) & (current.cuota == quota)
            ]
            out["cuota_adelantada"] = int(
                (current.completo.notna() & (current.completo < limit)).any()
            )
        code = self.groups[client].unidad.dropna().iloc[0]
        # Sólo muestras que terminan ANTES de la fecha de vencimiento y el corte.
        eligible = [
            d
            for d in [
                "2026-09-20",
                "2026-10-04",
                "2026-10-11",
                "2026-10-18",
                "2026-11-01",
                "2026-11-08",
            ]
            if pd.Timestamp(d + " 18:00") < gpslimit
        ]
        day = max(eligible) if eligible else None
        gkey = (code, day)
        if gkey not in self.gcache:
            self.gcache[gkey] = (
                gps_features(code, day)
                if day
                else {k: (1 if k == "gps_sin_muestra" else np.nan) for k in GPS_COLS}
            )
        out.update(self.gcache[gkey])
        out["gps_fecha"] = day
        return out


def label(row):
    if row["comentario"] == "Refinanciada":
        return 0
    if pd.notna(row["completo"]):
        return int((row["completo"] - row["vence"]).days >= 7)
    return int(row["vence"] + pd.Timedelta(days=7) < SNAPSHOT)


def dataset(df, F, kind, cuts, maturity):
    rows = []
    maturity = pd.Timestamp(maturity) + pd.Timedelta(days=1)
    for day in cuts:
        cut = pd.Timestamp(day)
        target = df[(df.vence > cut) & (df.vence <= cut + pd.Timedelta(days=14))]
        for client, g in target.groupby("cliente"):
            if kind == "contrato":
                # No usar etiquetas cuyo seguimiento de 7 días aún no terminó.
                if (g.vence.max() + pd.Timedelta(days=7)) >= maturity:
                    continue
                f = F.one(client, day)
                f.update(
                    cliente=client, corte=day, y=max(label(r) for _, r in g.iterrows())
                )
                rows.append(f)
            else:
                # Cambio de regla: excluye mora al corte INCLUYENDO refinanciadas.
                old = df[
                    (df.cliente == client) & (df.vence <= cut - pd.Timedelta(days=7))
                ]
                if (
                    old.completo.isna() | (old.completo >= cut + pd.Timedelta(days=1))
                ).any():
                    continue
                for _, r in g.iterrows():
                    if r.vence + pd.Timedelta(days=7) >= maturity:
                        continue
                    f = F.one(client, day, r.vence, r.cuota)
                    f.update(cliente=client, corte=day, y=label(r))
                    rows.append(f)
    return pd.DataFrame(rows)


def model():
    return make_pipeline(
        SimpleImputer(strategy="constant", fill_value=-1, keep_empty_features=True),
        HistGradientBoostingClassifier(
            max_iter=120,
            max_leaf_nodes=7,
            min_samples_leaf=25,
            learning_rate=0.05,
            l2_regularization=10,
            early_stopping=False,
            random_state=2026,
        ),
    )


def metrics(y, p):
    n = len(y)
    k = math.ceil(0.2 * n)
    top = np.argsort(-p, kind="stable")[:k]
    positives = int(np.sum(y))
    hits = int(np.asarray(y)[top].sum())
    return dict(
        n=n,
        positivos=positives,
        top20=k,
        aciertos_top20=hits,
        recall20=hits / positives if positives else None,
        precision20=hits / k,
        average_precision=float(average_precision_score(y, p)),
        brier=float(brier_score_loss(y, p)),
    )


def main():
    warnings.filterwarnings("ignore", message="Skipping features")
    df = load()
    F = Features(df)
    (ROOT / "resultados").mkdir(exist_ok=True)
    reports = {}
    chosen = {}
    models = {}
    for kind in ["contrato", "cuota"]:
        valcut = "2026-10-11" if kind == "contrato" else "2026-10-18"
        traincuts = (
            ["2026-09-13", "2026-09-20"]
            if kind == "contrato"
            else ["2026-09-13", "2026-09-20", "2026-09-27", "2026-10-04"]
        )
        train = dataset(df, F, kind, traincuts, valcut)
        val = dataset(df, F, kind, [valcut], "2026-11-01")
        print(
            kind,
            "train",
            len(train),
            "val",
            len(val),
            "positivos",
            int(val.y.sum()),
            flush=True,
        )
        rep = {
            "corte_validacion": valcut,
            "entrenamiento_cortes": traincuts,
            "etiquetas_train_disponibles_antes_de_validacion": True,
            "pagos": None,
            "pagos_gps": None,
        }
        scores = {}
        for name, cols in [("pagos", PAY_COLS), ("pagos_gps", PAY_COLS + GPS_COLS)]:
            m = model().fit(train[cols], train.y)
            p = m.predict_proba(val[cols])[:, 1]
            if kind == "cuota":
                p = np.where(val.cuota_adelantada == 1, 0, p)
            rep[name] = metrics(val.y, p)
            scores[name] = rep[name]["recall20"] or 0
        # GPS se conserva sólo si aumenta recall, o empata y mejora Brier.
        use = scores["pagos_gps"] > scores["pagos"] or (
            scores["pagos_gps"] == scores["pagos"]
            and rep["pagos_gps"]["brier"] < rep["pagos"]["brier"]
        )
        name = "pagos_gps" if use else "pagos"
        chosen[kind] = name
        cols = PAY_COLS + (GPS_COLS if use else [])
        rep["modelo_elegido"] = name
        rep["delta_recall20"] = scores["pagos_gps"] - scores["pagos"]
        rep["gps_disponible_validacion"] = int((val.gps_sin_muestra == 0).sum())
        reports[kind] = rep
        finalcuts = [
            "2026-09-13",
            "2026-09-20",
            "2026-09-27",
            "2026-10-04",
            "2026-10-11",
        ] + (["2026-10-18"] if kind == "cuota" else [])
        full = dataset(df, F, kind, finalcuts, "2026-11-01")
        models[kind] = (model().fit(full[cols], full.y), cols)
    alerts = []
    for kind, file in [
        ("contrato", "plantilla_predicciones.csv"),
        ("cuota", "plantilla_predicciones_cuota.csv"),
    ]:
        template = pd.read_csv(ROOT / "datos" / file, dtype={"codigo_cliente": str})
        features = []
        for _, r in template.iterrows():
            day = "2026-11-01"
            if kind == "cuota":
                due = pd.Timestamp(r.fecha_esperada)
                # No usar 8 nov para cuotas que ya vencieron: regla estricta.
                day = (
                    "2026-11-08" if due >= pd.Timestamp("2026-11-09") else "2026-11-01"
                )
                f = F.one(r.codigo_cliente, day, due, int(r.n_cuota))
            else:
                f = F.one(r.codigo_cliente, day)
            features.append(f)
        X = pd.DataFrame(features)
        m, cols = models[kind]
        p = m.predict_proba(X[cols])[:, 1]
        if kind == "cuota":
            p = np.where(X.cuota_adelantada == 1, 0, p)
        template["probabilidad"] = np.round(p, 8)
        template.to_csv(
            ROOT / "predicciones" / f"predicciones_{kind}.csv",
            index=False,
            float_format="%.8f",
        )
        k = math.ceil(0.2 * len(template))
        top = set(np.argsort(-p, kind="stable")[:k])
        reports[kind]["predicciones"] = len(template)
        reports[kind]["gps_muestra_disponible_prediccion"] = int(
            (X.gps_sin_muestra == 0).sum()
        )
        reports[kind]["top20_alertas"] = k
        if kind == "contrato":
            for n, (_, r) in enumerate(template.iterrows()):
                f = features[n]
                motives = []
                if f["hist_pendientes7"] > 0:
                    motives.append(
                        "Presenta cuotas históricas con 7 o más días pendientes al corte"
                    )
                if f["hist_ultimas3_atraso"] >= 2:
                    motives.append("Las últimas tres cuotas muestran demora observable")
                if f["hist_tasa_atraso7"] >= 0.2:
                    motives.append("Hay antecedentes de atraso de al menos siete días")
                if f["hist_parciales"] > 0:
                    motives.append("Existe pago parcial sin completar al corte")
                if not motives:
                    motives.append(
                        "Patrón de pagos y calendario similar a casos históricos de riesgo"
                    )
                gps = (
                    "Sin muestra GPS; revisar cobertura antes de inferir actividad"
                    if f["gps_sin_muestra"]
                    else f"Muestra GPS de 6 h: cobertura {f['gps_cobertura']:.0%}; no representa toda la semana"
                )
                action = (
                    "Revisión humana del saldo y contacto de apoyo para acordar fecha de pago"
                    if f["hist_pendientes7"]
                    else "Contacto preventivo para confirmar vencimiento y detectar dificultad de pago"
                )
                alerts.append(
                    dict(
                        codigo_cliente=r.codigo_cliente,
                        probabilidad=float(p[n]),
                        alerta=n in top,
                        motivo="; ".join(motives),
                        accion=action,
                        gps=gps,
                        gps_cobertura=(
                            None
                            if pd.isna(f["gps_cobertura"])
                            else float(f["gps_cobertura"])
                        ),
                        hist_atraso_ultima=(
                            None
                            if pd.isna(f["hist_atraso_ultima"])
                            else float(f["hist_atraso_ultima"])
                        ),
                        pendientes=int(f["hist_pendientes"]),
                        estado="Pendiente de revisión",
                    )
                )
    reports["limitaciones"] = [
        "Validación retrospectiva interna; no hay resultados reales de noviembre.",
        "Ventanas GPS de seis horas en domingos seleccionados; no miden kilómetros diarios o semanales.",
        "Modelos elegidos con la misma validación: métricas de selección, sin test independiente.",
        "Etiquetas por contrato: alguna cuota con vencimiento en los siguientes 14 días alcanza atraso >=7; confirmar interpretación si el sponsor mide fecha de cruce en vez de vencimiento.",
        "Para cuotas del 2 al 8 de noviembre sólo se usa corte 1 nov; para las del 9 al 15 se permite GPS del 8 nov sin actualizar pagos posteriores al 1 nov.",
    ]
    (ROOT / "resultados/metricas.json").write_text(
        json.dumps(reports, indent=2, ensure_ascii=False)
    )
    pd.DataFrame([a for a in alerts if a["alerta"]]).sort_values(
        "probabilidad", ascending=False
    ).to_csv(ROOT / "resultados/alertas_cobranza.csv", index=False)
    (ROOT / "resultados/alertas.json").write_text(
        json.dumps(
            sorted(alerts, key=lambda x: -x["probabilidad"]),
            ensure_ascii=False,
            indent=2,
        )
    )
    # Para la demo pública, únicamente datos sintéticos; casos reales quedan locales.
    public = {"metricas": reports, "alertas": []}
    for i in range(12):
        public["alertas"].append(
            dict(
                codigo_cliente=f"DEMO{i+1:03d}",
                probabilidad=round(0.82 - i * 0.045, 3),
                gps_cobertura=[0.92, 0.58, None][i % 3],
                hist_atraso_ultima=[3, 1, 0][i % 3],
                pendientes=i % 3,
                alerta=i < 3,
                motivo=(
                    "Ejemplo ilustrativo: demora en cuotas recientes"
                    if i % 2
                    else "Ejemplo ilustrativo: antecedente de atraso"
                ),
                gps="Datos sintéticos para demostrar el flujo. Sin ubicación personal.",
                accion="Contacto preventivo para confirmar vencimiento y detectar dificultad de pago",
                estado="Por revisar",
            )
        )
    (ROOT / "app/demo.json").write_text(
        json.dumps(public, ensure_ascii=False, indent=2)
    )
    checks = []
    for kind, file, count in [
        ("contrato", "plantilla_predicciones.csv", 492),
        ("cuota", "plantilla_predicciones_cuota.csv", 702),
    ]:
        src = pd.read_csv(ROOT / "datos" / file)
        out = pd.read_csv(ROOT / "predicciones" / f"predicciones_{kind}.csv")
        ids = [c for c in src if c != "probabilidad"]
        assert len(out) == count and list(out) == list(src)
        assert out[ids].equals(src[ids]) and not out[ids].duplicated().any()
        assert out.probabilidad.notna().all() and out.probabilidad.between(0, 1).all()
        checks.append(
            {
                "archivo": f"predicciones_{kind}.csv",
                "filas": count,
                "plantilla_exacta": True,
                "probabilidades_validas": True,
                "sha256": hashlib.sha256(
                    (ROOT / "predicciones" / f"predicciones_{kind}.csv").read_bytes()
                ).hexdigest(),
            }
        )
    (ROOT / "resultados/verificacion.json").write_text(json.dumps(checks, indent=2))
    print(json.dumps(reports, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
