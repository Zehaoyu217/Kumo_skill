"""The wrappers in skills/kumo/tools against real (cached) weights on small data: they run, the guards
inside them fire, and the outputs have the documented shape. Skips if the weights cannot load.

python -m unittest discover -s .specs/kumo/harness/tests -p 'test_wrappers.py' -v
"""
import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "skills" / "kumo" / "tools"))
sys.path.insert(0, str(ROOT / ".specs" / "kumo" / "harness"))

try:
    import torch
    torch.set_num_threads(2)
    import sdm
    sdm.models.KumoTabular(task="regression", size="small")
    WEIGHTS = True
except Exception:  # no weights: the guard tests still cover the traps
    WEIGHTS = False

import guards as G  # noqa: E402


@unittest.skipUnless(WEIGHTS, "weights do not load")
class TabularWrappers(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import generators as GEN
        hist, _ = GEN.make_macro_panel(n_lines=4, n_q=40, seed=3)
        cls.ctx, cls.qry, _ = GEN.split_panel(hist, n_test_q=4)
        cls.feats = GEN.FEATS

    def test_regress_quantiles(self):
        import tabular as T
        xc, yc, xq = T.tables(self.ctx, self.qry, self.feats, "y", {"line": "categorical", "qtr": "categorical"})
        q = T.regress(xc, yc, xq, size="small", num_estimators=1, seed=0)
        self.assertEqual(q.shape, (len(self.qry), 999))
        self.assertTrue((q["q050"] <= q["q950"]).all())

    def test_level_target_guard_inside_regress(self):
        import tabular as T
        ctx = self.ctx.assign(level=np.linspace(1, 2, len(self.ctx)))
        qry = self.qry.assign(level=np.linspace(2.1, 2.3, len(self.qry)))
        xc, yc, xq = T.tables(ctx, qry, self.feats, "level", {"line": "categorical", "qtr": "categorical"})
        with self.assertRaises(G.GuardError):
            T.regress(xc, yc, xq, size="small", num_estimators=1, y_reference=qry["level"])

    def test_classify_by_label_and_seed_guard(self):
        import tabular as T
        rng = np.random.default_rng(0)
        df = pd.DataFrame({"a": rng.normal(size=300), "b": rng.normal(size=300)})
        df["y"] = (df["a"] + rng.normal(size=300) > 0.5).astype(int)
        xc, yc, xq = T.tables(df[:250], df[250:], ["a", "b"], "y", {"y": "categorical"})
        p = T.classify(xc, yc, xq, size="small", num_estimators=1, seed=1)
        self.assertEqual(sorted(p.labels), ["0", "1"])
        self.assertEqual(len(p["1"]), 50)
        with self.assertRaises(G.GuardError):
            T.classify(xc, yc, xq, size="small", num_estimators=1, seed=None)

    def test_classify_bool_and_float_targets(self):  # benchmark round 1: a bool y failed, a float y gave '1.0'
        import tabular as T
        rng = np.random.default_rng(0)
        df = pd.DataFrame({"a": rng.normal(size=300), "b": rng.normal(size=300)})
        df["y"] = df["a"] + rng.normal(size=300) > 0.5
        xc, yc, xq = T.tables(df[:250], df[250:], ["a", "b"], "y")                         # bool, no override
        p = T.classify(xc, yc, xq, size="small", seed=1)
        self.assertEqual(sorted(p.labels), ["0", "1"])
        df["y"] = df["y"].astype(float)                                                   # float, no override
        xc, yc, xq = T.tables(df[:250], df[250:], ["a", "b"], "y")
        p = T.classify(xc, yc, xq, size="small", seed=1)
        self.assertEqual(len(p["1"]), 50)

    def test_scenario_requires_sign_check(self):
        import tabular as T
        ov = {"line": "categorical", "qtr": "categorical"}
        with self.assertRaises(G.GuardError):
            T.scenario(self.ctx, {"base": self.qry}, self.feats, "y", overrides=ov, size="small", num_estimators=1)
        chk = T.sign_check(self.ctx, self.qry, self.feats, "y", "gdp_g", 0.01, +1, overrides=ov,
                           min_share=0.0, size="small", num_estimators=1)
        self.assertTrue(chk["ok"])
        up = self.qry.assign(gdp_g=self.qry.gdp_g + 0.01)             # pushes some rows past the context max
        with self.assertRaises(G.GuardError) as e:                        # tab-range-cap: capped there
            T.scenario(self.ctx, {"base": self.qry, "up": up}, self.feats, "y", overrides=ov, size="small",
                       num_estimators=1)
        self.assertEqual(e.exception.result["guard"], "feature_range")
        out = T.scenario(self.ctx, {"base": self.qry, "up": up}, self.feats, "y", overrides=ov, size="small",
                         num_estimators=1, allow={"feature_range": "test: shape only"})
        self.assertEqual(set(out), {"base", "up"})
        with self.assertRaises(G.GuardError):                             # a driver never sign-checked
            T.scenario(self.ctx, {"base": self.qry}, self.feats, "y", overrides=ov, drivers=["rate_10y"],
                       size="small", num_estimators=1)

    @unittest.skipUnless(WEIGHTS and torch.backends.mps.is_available(), "no Apple MPS")
    def test_sign_check_and_scenario_on_mps(self):   # both built CPU tables and moved them: the float64 trap
        import tabular as T
        ov = {"line": "categorical", "qtr": "categorical", "band": "categorical"}
        band = lambda f: f.assign(band=(f.gdp_g > 0).astype(float) / 2)        # noqa: E731  float64 categorical
        ctx, qry, feats = band(self.ctx), band(self.qry), self.feats + ["band"]
        chk = T.sign_check(ctx, qry, feats, "y", "gdp_g", 0.01, +1, overrides=ov, min_share=0.0,
                           size="small", device="mps")
        self.assertTrue(chk["ok"])
        out = T.scenario(ctx, {"base": qry}, feats, "y", overrides=ov, size="small", device="mps")
        self.assertEqual(len(out["base"]), len(qry))

    @unittest.skipUnless(WEIGHTS and torch.backends.mps.is_available(), "no Apple MPS")
    def test_tables_on_mps_casts_float64(self):
        import tabular as T
        from sklearn.datasets import load_diabetes
        df = load_diabetes(as_frame=True).frame                # 'sex' is a float64 categorical
        feats = [c for c in df.columns if c != "target"]
        xc, yc, xq = T.tables(df[:300], df[300:], feats, "target", device="mps")
        q = T.regress(xc, yc, xq, size="small", num_estimators=1, seed=0, device="mps")
        self.assertEqual(q.shape, (142, 999))

    def test_report_needs_baseline(self):
        import tabular as T
        with self.assertRaises(G.GuardError):
            T.report({"rmse": 0.03}, None)
        self.assertEqual(T.report({"rmse": 0.03}, {"rmse": 0.031}, "a", "a")["baseline"], {"rmse": 0.031})


@unittest.skipUnless(WEIGHTS, "weights do not load")
class ForecastWrappers(unittest.TestCase):
    def test_kumo_forecast_guards_and_shape(self):
        import forecast as F
        y = np.cumsum(np.random.default_rng(0).normal(size=600))
        with self.assertRaises(G.GuardError):
            F.kumo_forecast(y[:400], horizon=13)
        with self.assertRaises(G.GuardError):
            F.kumo_forecast(y, horizon=13, x_hist=y[:, None], x_future=np.ones((13, 1)))
        self.assertEqual(F.kumo_forecast(y, horizon=13).shape, (13, 1))

    @unittest.skipUnless(WEIGHTS and torch.backends.mps.is_available(), "no Apple MPS")
    def test_forecast_wrappers_on_mps(self):        # blind test R: chronos2 left its inputs on CPU
        import forecast as F
        y = np.cumsum(np.random.default_rng(2).normal(size=600))
        with self.assertRaises(ValueError):            # sdm's Kumo Forecast casts to float64 (fc-mps)
            F.kumo_forecast(y, horizon=13, device="mps")
        out = F.chronos2(y[:120], x_hist=np.ones((120, 1)), x_future=np.ones((8, 1)), device="mps")
        self.assertEqual(out.shape, (8, 21))

    def test_chronos2_columns_must_match(self):
        import forecast as F
        y = np.cumsum(np.random.default_rng(1).normal(size=120))
        with self.assertRaises(ValueError):
            F.chronos2(y, x_hist=np.ones((120, 2)), x_future=np.ones((8, 1)))
        out = F.chronos2(y, x_hist=np.ones((120, 1)), x_future=np.ones((8, 1)))
        self.assertEqual(out.shape, (8, 21))

    def test_lead_found_and_gated(self):             # K1-22: lead() finds a planted lead, gates out noise
        import forecast as F
        rng = np.random.default_rng(3)
        x = np.cumsum(rng.normal(size=400))
        y = np.r_[np.zeros(3), x[:-3]] + rng.normal(0, 0.5, 400)          # x leads y by 3
        info = F.lead(y, x, max_lag=8)
        self.assertEqual((info["lag"], info["use"]), (3, True))
        self.assertIs(type(info["use"]), bool)
        self.assertFalse(F.lead(y, rng.normal(size=400), max_lag=8)["use"])
        bands, info = F.chronos2_lead(y, x, horizon=8)
        self.assertEqual((bands.shape, info["lag"]), ((8, 21), 3))


if __name__ == "__main__":
    unittest.main()
