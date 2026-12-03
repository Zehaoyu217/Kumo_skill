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


class PlaceboColumn(unittest.TestCase):
    """placebo_column: a shuffle for rows without time, a circular time shift (within groups) with time= (K1-39)."""

    def test_shift_keeps_values_and_autocorrelation(self):
        import generators as GEN
        import tabular as T
        hist, _ = GEN.make_macro_panel(n_lines=3, n_q=60, seed=5)
        rng = np.random.default_rng(0)
        out = T.placebo_column(hist, "rate_10y", rng, time="quarter_end", group="line")
        for line, g in hist.assign(p=out).groupby("line"):
            self.assertEqual(sorted(np.round(g["p"], 12)), sorted(np.round(g["rate_10y"], 12)))   # same values
            ac = lambda x: np.corrcoef(x[:-1], x[1:])[0, 1]                                      # noqa: E731
            self.assertGreater(ac(g["p"].to_numpy()), 0.5)                    # still persistent (phi 0.95)
            self.assertFalse(np.allclose(g["p"].to_numpy(), g["rate_10y"].to_numpy()))       # but moved
        shuffled = T.placebo_column(hist, "rate_10y", np.random.default_rng(0))
        self.assertLess(abs(np.corrcoef(shuffled[:-1], shuffled[1:])[0, 1]), 0.3)          # a shuffle is noise
        with self.assertRaises(ValueError):           # cold review, item 3: one series for every line is wrong
            T.placebo_column(hist, "y_lag4", rng, time="quarter_end")
        same = T.placebo_column(hist, "rate_10y", rng, time="quarter_end")                # a macro column is fine
        self.assertEqual(len(same), len(hist))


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
                           min_share=0.0, placebo=0, size="small", num_estimators=1)
        self.assertTrue(chk["ok"])
        self.assertIn("no placebo band", chk["note"])
        up = self.qry.assign(gdp_g=self.qry.gdp_g + 3 * self.ctx.gdp_g.std())   # more than 1 SD past the context max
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

    def test_sign_check_placebo_band(self):        # grill round 5, finding 10: zero-effect drivers passed
        import fitted as FT
        import tabular as T
        ov = {"line": "categorical", "qtr": "categorical"}
        with self.assertRaises(ValueError):                              # 9 placebos cannot reach p <= 0.05
            T.sign_check(self.ctx, self.qry, self.feats, "y", "rate_10y", 0.002, +1, overrides=ov, placebo=9,
                         size="small")
        chk = T.sign_check(self.ctx, self.qry, self.feats, "y", "rate_10y", 0.002, +1, overrides=ov,
                           min_share=0.0, size="small", num_estimators=1, seed=0)
        self.assertEqual(chk["placebo_n"], 19)
        self.assertEqual(len(chk["placebo_deltas"]), 19)
        self.assertEqual(chk["ok"], chk["ok_without_placebo"] and chk["p_placebo"] <= 0.05)
        self.assertIs(FT.LAST.context is not None, True)
        self.assertTrue(np.allclose(FT.LAST.context["rate_10y"].to_numpy(), self.ctx["rate_10y"].to_numpy()))

    def test_gradients_mapped_back(self):              # grill round 5, finding 11; K1-38
        import tabular as T
        ov = {"line": "categorical", "qtr": "categorical"}
        ctx = self.ctx.assign(count=(np.arange(len(self.ctx)) % 4).astype(int))           # a discrete column
        qry = self.qry.assign(count=(np.arange(len(self.qry)) % 4).astype(int))
        feats = self.feats + ["count"]
        f4 = T.fit(ctx, feats, "y", task="regression", overrides=ov, size="small", num_estimators=2, seed=0)
        with self.assertRaises(ValueError):                             # the explainer needs one estimator
            T.gradients(f4, qry)
        f = T.fit(ctx, feats, "y", task="regression", overrides=ov, size="small", num_estimators=1, seed=0)
        g = T.gradients(f, qry.iloc[:8])
        self.assertIn("count", g.attrs["discrete"])
        self.assertTrue(g["count"].isna().all())
        self.assertNotIn("line", g.columns)                             # categorical: no gradient
        e = 0.01 * float(ctx["gdp_g"].std())
        rows = qry.iloc[:8].reset_index(drop=True)
        med = lambda r: f.predict(r, check=False)["q500"].to_numpy()   # noqa: E731
        fd = (med(rows.assign(gdp_g=rows.gdp_g + e)) - med(rows.assign(gdp_g=rows.gdp_g - e))) / (2 * e)
        self.assertEqual(np.sign(g["gdp_g"].mean()), np.sign(fd.mean()))  # the recipe's flips undone

    @unittest.skipUnless(WEIGHTS and torch.backends.mps.is_available(), "no Apple MPS")
    def test_sign_check_and_scenario_on_mps(self):   # both built CPU tables and moved them: the float64 trap
        import tabular as T
        ov = {"line": "categorical", "qtr": "categorical", "band": "categorical"}
        band = lambda f: f.assign(band=(f.gdp_g > 0).astype(float) / 2)        # noqa: E731  float64 categorical
        ctx, qry, feats = band(self.ctx), band(self.qry), self.feats + ["band"]
        chk = T.sign_check(ctx, qry, feats, "y", "gdp_g", 0.01, +1, overrides=ov, min_share=0.0,
                           placebo=0, size="small", device="mps")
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


@unittest.skipUnless(WEIGHTS, "weights do not load")
class ContextAttribution(unittest.TestCase):
    """context_attention reads the in-context layers without changing a prediction; context_influence leaves
    groups out by refitting (round 7, K1-41 and K1-42)."""

    @classmethod
    def setUpClass(cls):
        rng = np.random.default_rng(0)
        X = rng.normal(size=(304, 3))
        df = pd.DataFrame(X, columns=["a", "b", "c"]).assign(y=2 * X[:, 0] - X[:, 1] + 0.1 * rng.normal(size=304))
        cls.ctx, cls.qry = df.iloc[:300].reset_index(drop=True), df.iloc[300:].reset_index(drop=True)
        plants = pd.concat([cls.qry.iloc[[0]]] * 3).assign(y=float(cls.qry["y"].iloc[0]) + 8.0)
        cls.ctx_p = pd.concat([cls.ctx, plants], ignore_index=True)        # rows 300-302: look-alikes of query 0

    def test_attention_shares_and_plants(self):
        import fitted as FT
        import tabular as T
        fit = T.fit(self.ctx_p, ["a", "b", "c"], "y", task="regression", size="small", seed=0)
        before = fit.predict(self.qry, check=False)["q500"].to_numpy()
        mat = T.context_attention(fit, self.qry, top=None)
        self.assertEqual(mat.shape, (4, 303))
        np.testing.assert_allclose(mat.sum(axis=1), 1.0, atol=1e-4)
        np.testing.assert_allclose(fit.predict(self.qry, check=False)["q500"], before)   # the tap changed nothing
        top = T.context_attention(fit, self.qry.iloc[:1], top=3)
        self.assertEqual(set(top["context_row"]), {300, 301, 302})
        self.assertEqual(list(top.columns[:4]), ["query", "rank", "context_row", "share"])
        self.assertEqual(T.context_attention(fit, self.qry, layer="mean", top=None).shape, (4, 303))
        infl = T.context_influence(fit, self.qry.iloc[:1], {"plants": [300, 301, 302], "other": range(10)})
        self.assertGreater(abs(infl.loc["plants", 0]), 5 * abs(infl.loc["other", 0]))
        self.assertEqual(list(infl["rows_left_out"]), [3, 10])
        self.assertIs(FT.LAST, fit)                                         # refits do not replace the Fit
        with self.assertRaises(ValueError):
            T.context_influence(fit, self.qry, {"all": range(303)})          # nothing left to condition on

    def test_two_estimators_and_classification(self):
        import tabular as T
        fit = T.fit(self.ctx, ["a", "b", "c"], "y", task="regression", size="small", num_estimators=2, seed=0)
        self.assertEqual(T.context_attention(fit, self.qry, top=None).shape, (4, 300))
        cls_ctx = self.ctx.assign(up=(self.ctx["y"] > 0).astype(int))
        fc = T.fit(cls_ctx, ["a", "b", "c"], "up", task="classification", size="small", seed=1)
        self.assertEqual(T.context_attention(fc, self.qry, top=None).shape, (4, 300))
        infl = T.context_influence(fc, self.qry, "up", label="1")
        self.assertEqual(sorted(infl.index.tolist()), [0, 1])
        self.assertEqual(infl.attrs["label_missing"], [1])                   # no positive rows left: P(1) read as 0
        base = np.asarray(fc.predict(self.qry, check=False)["1"], float)
        np.testing.assert_allclose(infl.loc[1, [0, 1, 2, 3]].to_numpy(float), base, atol=1e-6)
        with self.assertRaises(ValueError):
            T.context_influence(fc, self.qry, "up")                          # classification needs label=
        with self.assertRaises(G.GuardError):
            T.context_influence(fc, self.qry, "up", label=1)                 # a label is read by its string
        y12 = pd.qcut(self.ctx["y"], 12, labels=False)                       # more than 10 classes: coded passes
        fc12 = T.fit(self.ctx.assign(k=y12), ["a", "b", "c"], "k", task="classification", size="small", seed=1)
        self.assertEqual(T.context_attention(fc12, self.qry, top=None).shape, (4, 300))

    def test_edge_cases_from_the_cold_review(self):
        import tabular as T
        ctx = self.ctx.assign(flag=(np.arange(300) % 2).astype(float)).rename(columns={"c": "share"})
        qry = self.qry.assign(flag=1.0).rename(columns={"c": "share"})
        fit = T.fit(ctx, ["a", "b", "share", "flag"], "y", task="regression", size="small", seed=0)
        top = T.context_attention(fit, qry.iloc[:1], top=2)                 # a feature named like an output column
        self.assertEqual(list(top.columns[:4]), ["query", "rank", "context_row", "share"])
        self.assertIn("share_value", top.columns)
        infl = T.context_influence(fit, qry.iloc[:1], "flag")               # either half leaves flag constant
        self.assertEqual(sorted(infl.attrs["recipe_changed"]), [0.0, 1.0])
        labels = np.array(["a"] * 150 + ["b"] * 140 + [None] * 10, dtype=object)
        infl2 = T.context_influence(fit, qry.iloc[:1], labels)              # missing labels form their own group
        self.assertEqual(set(infl2.index), {"a", "b", "(missing)"})
        self.assertEqual(infl2.attrs["recipe_changed"], {})


if __name__ == "__main__":
    unittest.main()
