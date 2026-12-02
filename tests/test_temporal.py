import unittest, sys
from pathlib import Path
import pandas as pd
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from modelo import Features, label, gps_features, PAY_COLS
from servidor import planificar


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

    def test_refinancing_is_not_unpaid_label(self):
        self.assertEqual(
            label(
                {
                    "comentario": "Refinanciada",
                    "completo": pd.NaT,
                    "vence": pd.Timestamp("2026-09-01"),
                }
            ),
            0,
        )

    def test_no_gps_is_unknown(self):
        f = gps_features("TESTAA0000", "2026-11-01")
        self.assertEqual(f["gps_sin_muestra"], 1)
        self.assertTrue(np.isnan(f["gps_km_observados"]))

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
