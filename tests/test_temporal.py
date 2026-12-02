import unittest, sys
from unittest.mock import patch
from pathlib import Path
import pandas as pd
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from modelo import Features, dataset, label, gps_features, PAY_COLS
from servidor import planificar
from gps_local import recorridos_distritales, resumir, resumir_actividad
from datetime import date


class Temporal(unittest.TestCase):
    def fixture(self):
        return pd.DataFrame(
            [
                dict(
                    cliente="TEST",
                    unidad="TESTAA0000",
                    cuota=1,
                    vence=pd.Timestamp("2026-09-01"),
                    completo=pd.Timestamp("2026-09-02"),
                    primero=pd.Timestamp("2026-09-02"),
                    comentario="",
                    n_pagos=1,
                ),
                dict(
                    cliente="TEST",
                    unidad="TESTAA0000",
                    cuota=2,
                    vence=pd.Timestamp("2026-09-08"),
                    completo=pd.Timestamp("2026-09-15"),
                    primero=pd.Timestamp("2026-09-09"),
                    comentario="",
                    n_pagos=3,
                ),
                dict(
                    cliente="TEST",
                    unidad="TESTAA0000",
                    cuota=3,
                    vence=pd.Timestamp("2026-09-15"),
                    completo=pd.NaT,
                    primero=pd.NaT,
                    comentario="",
                    n_pagos=0,
                ),
            ]
        )

    def test_future_payment_invariance(self):
        df = self.fixture()
        a = Features(df).one("TEST", "2026-09-10")
        df.loc[1, "completo"] = pd.Timestamp("2026-10-10")
        df.loc[1, "n_pagos"] = 99
        b = Features(df).one("TEST", "2026-09-10")
        for k in PAY_COLS:
            self.assertTrue((pd.isna(a[k]) and pd.isna(b[k])) or a[k] == b[k], k)

    def test_refinancing_only_counts_after_next_payment_is_known(self):
        cuota = {
            "comentario": "Refinanciada",
            "completo": pd.NaT,
            "vence": pd.Timestamp("2026-09-01"),
            "pago_siguiente": pd.Timestamp("2026-09-20"),
        }
        self.assertEqual(label(cuota, pd.Timestamp("2026-09-20")), 1)
        self.assertEqual(label(cuota, pd.Timestamp("2026-09-21")), 0)
        self.assertEqual(label(dict(cuota, pago_siguiente=pd.NaT)), 1)

    def test_contract_target_uses_date_when_seven_days_are_reached(self):
        casos = [
            ("antes_del_corte", "2026-10-04", None, 0),
            ("primer_dia", "2026-10-05", None, 1),
            ("ultimo_dia", "2026-10-18", "2026-10-25", 1),
            ("fuera_de_ventana", "2026-10-19", None, 0),
            ("pago_a_los_seis", "2026-10-18", "2026-10-24", 0),
        ]
        filas = []
        for cliente, fecha, pago, _ in casos:
            for numero, vence, completo in [(1, fecha, pago), (2, "2026-10-22", "2026-10-22")]:
                filas.append(dict(
                    cliente=cliente, unidad=cliente, cuota=numero, comentario="",
                    vence=pd.Timestamp(vence), completo=pd.Timestamp(completo),
                    primero=pd.NaT,
                ))
        df = pd.DataFrame(filas)
        F = Features(df)
        fechas = ["2026-10-11"]
        y = dataset(df, F, "contrato", fechas, "2026-10-25")
        self.assertEqual(y.set_index("cliente").y.to_dict(), {c: valor for c, _, _, valor in casos})
        self.assertTrue(dataset(df, F, "contrato", fechas, "2026-10-24").empty)

    def test_refinancing_uses_the_next_quota_and_cutoff(self):
        df = self.fixture()
        df.loc[1, ["completo", "comentario"]] = [pd.NaT, "Refinanciada"]
        df.loc[2, "completo"] = pd.Timestamp("2026-09-25")
        F = Features(df)
        self.assertEqual(F.one("TEST", "2026-09-24")["hist_refinanciadas"], 0)
        self.assertEqual(F.one("TEST", "2026-09-25")["hist_refinanciadas"], 1)
        df.loc[2, "cuota"] = 4
        self.assertEqual(Features(df).one("TEST", "2026-09-25")["hist_refinanciadas"], 0)

    def test_no_gps_is_unknown(self):
        f = gps_features("TESTAA0000", "2026-11-01")
        self.assertEqual(f["gps_sin_muestra"], 1)
        self.assertTrue(np.isnan(f["gps_km_observados"]))

    def test_gps_activity_resumes_short_events_as_insufficient(self):
        puntos = [
            {"t": "2026-11-01 " + hora, "s": velocidad}
            for hora, velocidad in [
                ("05:58:00", 0),
                ("05:59:00", 0),
                ("06:00:00", 5),
                ("06:00:05", 7),
                ("06:00:20", 8),
                ("06:08:00", 9),
                ("06:08:04", 9),
            ]
        ]
        datos = resumir({"historial": {"items": [{"positions": puntos}]}}, date(2026, 11, 1))
        self.assertEqual(
            [(p["inicio"], p["fin"], p["estado"]) for p in datos["periodos"]],
            [(0, 86400, "desconocido")],
        )
        self.assertEqual(datos["bloques"][23]["detenido"], 2)

    def test_gps_summary_distinguishes_mixed_activity_from_missing_signal(self):
        periodos = [
            {"inicio": 0, "fin": 240, "estado": "movimiento"},
            {"inicio": 240, "fin": 390, "estado": "detenido"},
            {"inicio": 390, "fin": 510, "estado": "movimiento"},
            {"inicio": 510, "fin": 840, "estado": "detenido"},
            {"inicio": 840, "fin": 86400, "estado": "desconocido"},
        ]
        self.assertEqual(
            resumir_actividad(periodos),
            [
                {"inicio": 0, "fin": 300, "estado": "movimiento"},
                {"inicio": 300, "fin": 600, "estado": "mixto"},
                {"inicio": 600, "fin": 900, "estado": "detenido"},
                {"inicio": 900, "fin": 86400, "estado": "desconocido"},
            ],
        )

    def test_daily_district_order_breaks_at_signal_gaps(self):
        recorridos = recorridos_distritales([
                (1, 0, 40, 4), (2, 50, 100, 5), (1, 110, 160, 5),
                (3, 500, 540, 4), (4, 550, 590, 5),
                (None, 600, 630, 7), (5, 640, 680, 4),
                (6, 690, 695, 2), (7, 700, 750, 6), (8, 760, 810, 5),
            ])
        self.assertEqual(
            [[p[0] for p in recorrido] for recorrido in recorridos],
            [[1, 2, 1], [3, 4], [7, 8]],
        )

    def test_daily_route_returns_approximate_observation_windows_in_order(self):
        puntos = [
            {"t": "2026-11-01 " + hora, "s": 20, "lat": -12, "lng": -distrito}
            for distrito, horas in [(1, ("08:27:00", "08:27:30", "08:28:00")),
                                    (2, ("08:31:00", "08:31:30", "08:32:00"))]
            for hora in horas
        ]
        with patch("gps_local.ubicar", side_effect=lambda x, y: int(-x)):
            gps = resumir({"historial": {"items": [{"positions": puntos}]}}, date(2026, 11, 1))
        self.assertEqual(gps["recorridos"], [[1, 2]])
        self.assertEqual(gps["franjas_recorrido"], [[[29700, 30600]]])

    def test_extra_week_cannot_enter_expired_quota(self):
        df = self.fixture()
        f = Features(df).one("TEST", "2026-11-08", pd.Timestamp("2026-11-04"), 50)
        self.assertLess(
            pd.Timestamp(f["gps_fecha"] + " 18:00"), pd.Timestamp("2026-11-04")
        )

    def test_payment_history_stays_frozen_on_nov1(self):
        df = self.fixture()
        F = Features(df)
        a = F.one("TEST", "2026-11-01", pd.Timestamp("2026-11-11"), 51)
        b = F.one("TEST", "2026-11-08", pd.Timestamp("2026-11-11"), 51)
        for k in PAY_COLS:
            self.assertTrue((pd.isna(a[k]) and pd.isna(b[k])) or a[k] == b[k], k)

    def test_agent_capacity_and_human_review(self):
        d = {
            "alertas": [
                dict(
                    codigo_cliente=f"D{i}",
                    probabilidad=i / 10,
                    motivo="m",
                    accion="a",
                    gps_cobertura=None,
                )
                for i in range(10)
            ]
        }
        p = planificar(d, 20)
        self.assertEqual([a["codigo_cliente"] for a in p["acciones"]], ["D9", "D8"])
        self.assertTrue(all(a["requiere_revision_humana"] for a in p["acciones"]))


if __name__ == "__main__":
    unittest.main()
