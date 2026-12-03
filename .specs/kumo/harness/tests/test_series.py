"""tools/series.py and round 8's guards: the backtest scores everything on the same origins from values known
at each origin, the verdict follows its rule, and the wrappers refuse what used to pass silently.

python -m unittest discover -s .specs/kumo/harness/tests -p 'test_series.py' -v
"""
import os
import sys
import tempfile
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
except Exception:  # no weights: the rule and the refusals are still tested
    WEIGHTS = False

import guards as G  # noqa: E402
import series as S  # noqa: E402


def _skill_report():
    """The skill's tools/report.py under its own name: the harness has a report.py of its own (RESULTS.md)."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("kumo_skill_report", ROOT / "skills" / "kumo" / "tools" / "report.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def quarterly(n=80, h=12, seed=0, slope=3.0):
    rng = np.random.default_rng(seed)
    x = pd.DataFrame({"a": rng.normal(size=n + h), "b": rng.normal(size=n + h)})
    y = 50 + slope * x["a"].to_numpy() + np.tile([1.5, -0.5, 0.0, -1.0], (n + h) // 4 + 1)[:n + h] + rng.normal(0, 1.0, n + h)
    return y, x


class Scores(unittest.TestCase):
    def test_mase_scale_is_the_history_seasonal_change(self):
        y = np.arange(20, dtype=float)
        self.assertAlmostEqual(S.mase_scale(y, 4), 4.0)
        self.assertAlmostEqual(S.mase_scale(y, 1), 1.0)
        self.assertAlmostEqual(S.mase([10.0, 10.0], [12.0, 6.0], y, 4), 3.0 / 4.0)

    def test_mape_is_refused_where_it_means_nothing(self):
        self.assertAlmostEqual(S.mape([100.0, 200.0], [110.0, 180.0]), 10.0)
        self.assertIsNone(S.mape([100.0, 0.0], [110.0, 5.0]))                 # a zero actual
        self.assertIsNone(S.mape([100.0, -20.0], [110.0, 5.0]))               # the sign changes
        self.assertIsNone(S.mape([100.0, 2.0], [110.0, 5.0], floor=5.0))      # an actual near zero
        self.assertAlmostEqual(S.wmape([100.0, -20.0], [110.0, 5.0]), 100 * 35 / 120)
        v, out = S.mape_where_defined([100.0, -20.0, 200.0], [110.0, 5.0, 180.0])   # the negative actual is left out
        self.assertAlmostEqual(v, 10.0)
        self.assertEqual(out, 1)
        self.assertEqual(S.mape_where_defined([0.0, 0.0], [1.0, 1.0]), (None, 2))

    def test_one_negative_actual_does_not_hide_mape(self):
        y, x = quarterly()
        y = y.copy()
        y[50] = -5.0                                             # one bad quarter inside the backtest windows
        bt = S.backtest(y[:80], x, horizon=12, season=4, models=[], extra={"flat": lambda yh, xh, xf: np.repeat(float(np.mean(yh[-8:])), len(xf))})
        t = bt.table().set_index("forecast")
        self.assertTrue(np.isfinite(t.loc["flat", "mape"]))
        self.assertGreater(t.loc["flat", "mape_left_out"], 0)
        self.assertIn("are left out", bt.summary())

    def test_simple_forecasts(self):
        f = S.simple_forecasts(np.arange(1, 13, dtype=float), 6, 4)
        self.assertEqual(list(f["naive"]), [12.0] * 6)
        self.assertEqual(list(f["seasonal_naive"]), [9.0, 10.0, 11.0, 12.0, 9.0, 10.0])
        self.assertEqual(list(f["mean_1s"]), [10.5] * 6)
        self.assertEqual(list(f["mean_2s"]), [8.5] * 6)
        self.assertEqual(list(f["season_mean"]), [5.0, 6.0, 7.0, 8.0, 5.0, 6.0])          # each quarter over 3 years
        self.assertEqual(list(S.simple_forecasts(np.arange(1, 7, dtype=float), 2, 4)["season_mean"]), [3.0, 4.0])


class Rule(unittest.TestCase):
    """The backtest and the verdict, with models passed as functions (no weights needed)."""

    def setUp(self):
        self.y, self.x = quarterly()
        self.seen = []

        def good(yh, xh, xf):                                   # the series' own law, fitted on the history given
            self.seen.append((len(yh), len(xh), len(xf)))
            b = np.linalg.lstsq(np.c_[np.ones(len(yh)), xh["a"]], yh, rcond=None)[0]
            return b[0] + b[1] * xf["a"].to_numpy()
        self.good = good
        self.bad = lambda yh, xh, xf: np.repeat(yh[-1] + 30.0, len(xf))

    def test_same_origins_and_only_the_past(self):
        bt = S.backtest(self.y[:80], self.x, horizon=12, season=4, models=[], extra={"law": self.good})
        self.assertEqual(bt.origins, [40, 44, 48, 52, 56, 60, 64, 68])            # a season apart, 12 before the end
        back = [s for s in self.seen if s[0] < 80]
        self.assertEqual(sorted(s[0] for s in back), bt.origins)                    # one call per origin
        self.assertTrue(all(a == b and c == 12 for a, b, c in self.seen))           # history rows, then the 12 given
        self.assertEqual(self.seen[-1], (80, 80, 12))                               # the final forecast
        for name in (*S.SIMPLE, "law"):       # everything on the same origins
            self.assertEqual(bt.preds[name].shape, (8, 12))
            self.assertFalse(np.isnan(bt.preds[name]).any())
        np.testing.assert_allclose(bt.actual[0], self.y[40:52])
        np.testing.assert_allclose(bt.scale[0], S.mase_scale(self.y[:40], 4))

    def test_a_clear_win_ships_and_a_loser_does_not(self):
        bt = S.backtest(self.y[:80], self.x, horizon=12, season=4, models=[], extra={"law": self.good})
        v = bt.verdict()
        self.assertEqual((v["ship"], v["shipped"]), ("model", "law"))
        self.assertLess(v["gain"], -2 * v["se"])
        self.assertIn(f"more than 2 standard errors of their difference ({2 * v['se']:.2f} MASE), the bar for a model to ship alone: it ships",
                      bt.summary())
        self.assertIn("That verdict is the standard: state it with what you ship", bt.summary())
        out = bt.forecast()
        np.testing.assert_allclose(out["forecast"], bt.final["law"])
        self.assertTrue((out["lo80"] < out["forecast"]).all() and (out["hi80"] > out["forecast"]).all())
        bt = S.backtest(self.y[:80], self.x, horizon=12, season=4, models=[], extra={"bad": self.bad})
        v = bt.verdict()
        self.assertGreater(v["gain"], 2 * v["se"])                                  # it loses by more than 2 SE
        self.assertEqual(v["ship"], "baseline")
        self.assertIn(v["shipped"], S.SIMPLE)
        np.testing.assert_allclose(bt.forecast()["forecast"], bt.final[v["default"]])
        self.assertIn("No model earned its place", bt.summary())
        self.assertRegex(bt.summary(), r"more than 2 standard errors of their difference \(\d+\.\d\d MASE\), the bar for dropping a model")

    def test_no_winner_ships_the_average(self):
        y, x = quarterly(slope=0.0, seed=4)                       # the driver does nothing
        # a model with no edge: the best simple forecast, pushed up at one origin and down at the next
        near = lambda yh, xh, xf: S.simple_forecasts(yh, len(xf), 4)["season_mean"] + (0.6 if (len(yh) // 4) % 2 else -0.6)  # noqa: E731
        bt = S.backtest(y[:80], x, horizon=12, season=4, models=[], extra={"law": near})
        b = bt.verdict()                                          # the default rule, gate_blend
        self.assertEqual(b["default"], "season_mean")
        self.assertLessEqual(abs(b["gain"]), 2 * b["se"])
        self.assertEqual(b["ship"], "blend")
        np.testing.assert_allclose(bt.forecast()["forecast"], (bt.final[b["default"]] + bt.final["law"]) / 2)
        self.assertIn("No model earned its place alone", bt.summary())
        # the verdict states its bar with the numbers, whatever it decides: a write-up that quotes it has stated its standard
        self.assertIn("The bar for a model to ship alone is a gain of more than 2 standard errors of their difference "
                      f"({2 * b['se']:.2f} MASE)", bt.summary())
        self.assertIn("pass it in extra= and rerun, so the same bar judges it", bt.summary())
        v = bt.verdict("gate")                                    # the strict gate never averages
        self.assertEqual(v["ship"], "baseline")
        self.assertRegex(bt.summary("gate"), r"did not beat .* by more than 2 standard errors of their difference \(\d+\.\d\d MASE\), "
                                             r"the bar for a model to ship alone")
        np.testing.assert_allclose(bt.forecast("gate")["forecast"], bt.final[v["default"]])
        self.assertNotIn("backtest origins fit this history", bt.summary())          # 8 origins: nothing to say
        # K1-51: an average chosen on 5 origins missed more often, so the summary says what it rests on.
        # A model that is the series' own law from every other origin and a pushed simple forecast from the rest
        law = lambda n0, h: 50 + np.tile([1.5, -0.5, 0.0, -1.0], (n0 + h) // 4 + 1)[n0:n0 + h]  # noqa: E731
        swing = lambda yh, xh, xf: (law(len(yh), len(xf)) if (len(yh) // 4) % 2  # noqa: E731
                                    else S.simple_forecasts(yh, len(xf), 4)["season_mean"] + 1.0)
        few = S.backtest(y[:80], x, horizon=12, season=4, max_origins=5, models=[], extra={"law": swing})
        self.assertEqual(few.verdict()["ship"], "blend")
        self.assertIn(f"Only 5 backtest origins fit this history: a model has little room to show a win, and {S.AVERAGE} rests on as few", few.summary())
        self.assertNotIn("rests on as few", few.summary("gate"))

    def test_origins_closer_than_a_season_count_for_less(self):  # K1-52; a session dropped a model at 2.4 plain standard errors
        self.assertEqual(S.counted_origins([40, 44, 48, 52], 4, 12), 4.0)            # a season apart: one each
        self.assertEqual(S.counted_origins([40, 48, 60], 4, 12), 3.0)                # further apart: still one each
        self.assertEqual(S.counted_origins([40, 42, 44, 46, 48], 4, 12), 3.0)        # half a season apart: half each
        self.assertEqual(S.counted_origins([40, 41, 42, 60, 61, 62], 4, 12), 3.0)    # two clumps
        self.assertEqual(S.counted_origins([40, 43, 46], 12, 3), 3.0)                # a whole horizon apart: nothing shared
        self.assertEqual(S.counted_origins([7], 4, 12), 1.0)
        y, x = quarterly(slope=0.0, seed=4)
        near = lambda yh, xh, xf: S.simple_forecasts(yh, len(xf), 4)["season_mean"] + (0.6 if (len(yh) // 4) % 2 else -0.6)  # noqa: E731
        wide = S.backtest(y[:80], x, horizon=12, season=4, models=[], extra={"law": near})
        v = wide.verdict()
        d = wide.per_origin("law") - wide.per_origin(v["default"])
        self.assertEqual(v["counted"], 8.0)
        self.assertAlmostEqual(v["se"], float(np.std(d, ddof=1) / np.sqrt(8)))        # the default spacing: every origin counts
        self.assertNotIn("closer than", wide.summary())
        dense = S.backtest(y[:80], x, horizon=12, season=4, step=1, max_origins=16, models=[], extra={"law": near})
        v = dense.verdict()
        d = dense.per_origin("law") - dense.per_origin(v["default"])
        self.assertEqual(len(dense.origins), 16)
        self.assertAlmostEqual(v["counted"], 1 + 15 / 4)
        self.assertAlmostEqual(v["se"], float(np.std(d, ddof=1) / np.sqrt(1 + 15 / 4)))
        self.assertIn("The 16 origins are closer than a season apart", dense.summary())
        self.assertIn("counts them as 4.8", dense.summary())
        self.assertEqual(dense.without_the_pick()["origins"], 16)                     # the left-out pick counts the same way
        # a loss between 2 plain standard errors and 2 counted ones no longer drops the model
        push = lambda yh, xh, xf: S.simple_forecasts(yh, len(xf), 4)["season_mean"] + (2.0 if len(yh) % 8 < 4 else 0.2)  # noqa: E731
        close = S.backtest(y[:80], x, horizon=12, season=4, step=1, max_origins=16, models=[], extra={"law": push})
        v = close.verdict()
        d = close.per_origin("law") - close.per_origin(v["default"])
        plain = float(np.std(d, ddof=1) / np.sqrt(len(d)))
        self.assertGreater(v["gain"], 2 * plain)                                      # counted in full, the model was dropped
        self.assertLessEqual(v["gain"], 2 * v["se"])
        self.assertEqual(v["ship"], "blend")

    def test_the_average_that_ships_is_scored_itself(self):     # graders: "the submitted blend was never scored"
        y, x = quarterly(slope=0.0, seed=4)
        near = lambda yh, xh, xf: S.simple_forecasts(yh, len(xf), 4)["season_mean"] + (0.6 if (len(yh) // 4) % 2 else -0.6)  # noqa: E731
        bt = S.backtest(y[:80], x, horizon=12, season=4, models=[], extra={"law": near})
        self.assertEqual(bt.verdict()["ship"], "blend")
        sc = bt.shipped_scores()
        avg = (bt.preds["season_mean"] + bt.preds["law"]) / 2
        self.assertAlmostEqual(sc["mase"], float(np.mean(np.abs(avg - bt.actual).mean(1) / bt.scale)))
        self.assertAlmostEqual(sc["mase_1-4"], float(np.mean(np.abs(avg - bt.actual)[:, :4].mean(1) / bt.scale)))
        text = bt.summary()
        row = [l for l in text.splitlines() if l.startswith(S.AVERAGE)]
        self.assertEqual(len(row), 1)                             # one row of the score table, with its own numbers
        self.assertIn(f"{sc['mase']:.2f}", row[0])
        self.assertIn(f"MAPE of {S.AVERAGE}", text)               # the expected error is the shipped forecast's own
        self.assertIn(f"Weakest origin for {S.AVERAGE}", text)
        # it is worse than the simple forecast on this backtest, and the summary says so with both numbers
        self.assertGreater(sc["mase"], bt.verdict()["default_mase"])
        self.assertIn(f"{S.AVERAGE} is no better than", text)
        self.assertIn('forecast("gate")', text)
        self.assertAlmostEqual(bt.shipped_scores("gate")["mase"], bt.verdict()["default_mase"])
        # one forecast alone: its row is in the table already
        one = S.backtest(self.y[:80], self.x, horizon=12, season=4, models=[], extra={"law": self.good})
        self.assertNotIn(S.AVERAGE, one.summary())
        self.assertAlmostEqual(one.shipped_scores()["mase"], float(one.table().set_index("forecast").loc["law", "mase"]))

    def test_the_rule_is_scored_without_its_own_pick(self):     # graders: picked and scored on the same origins
        bt = S.backtest(self.y[:80], self.x, horizon=12, season=4, models=[], extra={"law": self.good})
        w = bt.without_the_pick()
        self.assertEqual((w["origins"], w["candidates"]), (8, len(S.SIMPLE) + 1))
        # the law wins from any 7 origins, so every origin left out is forecast by it
        self.assertEqual(w["same_pick"] >= 1, True)
        self.assertAlmostEqual(w["shipped"], float(np.mean(bt.per_origin("law"))))
        # a simple forecast picked without an origin cannot beat, on that origin, the one picked with it
        self.assertGreaterEqual(w["simple"], bt.verdict()["default_mase"] - 1e-12)
        self.assertIn("Without the pick", bt.summary())
        y, x = quarterly(slope=0.0, seed=4)
        near = lambda yh, xh, xf: S.simple_forecasts(yh, len(xf), 4)["season_mean"] + (0.6 if (len(yh) // 4) % 2 else -0.6)  # noqa: E731
        blend = S.backtest(y[:80], x, horizon=12, season=4, models=[], extra={"law": near})
        for b in (bt, blend):                                     # the pick from every origin is the verdict
            for rule in S.RULES:
                v = b.verdict(rule)
                self.assertEqual(b._pick(rule, np.ones(8, bool)), (v["ship"], v["default"], v["model"]))
        # by hand for one origin left out
        keep = np.arange(8) != 3
        how, default, model = blend._pick("gate_blend", keep)
        d = blend.per_origin(model)[keep] - blend.per_origin(default)[keep]
        self.assertEqual(how == "blend", abs(d.mean()) <= 2 * d.std(ddof=1) / np.sqrt(7))
        self.assertEqual(default, min(S.SIMPLE, key=lambda n: blend.per_origin(n)[keep].mean()))
        with self.assertRaisesRegex(ValueError, "rule must be one of"):
            bt.without_the_pick("best")
        few = S.backtest(self.y[:80], self.x, horizon=12, season=4, max_origins=3, models=[], extra={"law": self.good})
        self.assertIsNone(few.without_the_pick())                 # three origins: nothing to leave out
        self.assertNotIn("Without the pick", few.summary())

    def test_the_band_is_checked_on_origins_it_was_not_made_from(self):    # graders: "coverage was not checked"
        bt = S.backtest(self.y[:80], self.x, horizon=12, season=4, models=[], extra={"law": self.good})
        c = bt.band_coverage()
        err = bt.actual - bt.preds["law"]                         # the law ships alone
        inside = total = 0
        for i in range(8):
            keep = np.arange(8) != i
            for a, b in ((0, 4), (4, 8), (8, 12)):
                e = err[keep][:, a:b].ravel()
                inside += int(np.sum((err[i, a:b] >= np.quantile(e, 0.1)) & (err[i, a:b] <= np.quantile(e, 0.9))))
                total += 4
        self.assertAlmostEqual(c, inside / total)
        self.assertTrue(0.4 < c <= 1.0)
        self.assertIn(f"it held {c:.0%} of that origin's actuals", bt.summary())
        self.assertAlmostEqual(bt.to_dict()["band_coverage"], c)
        # a forecast that is right except after one origin: the band made without that origin cannot hold it
        y = (np.tile([10.0, 12.0, 9.0, 11.0], 20) + np.random.default_rng(0).normal(0, 0.3, 80)
             + np.r_[np.zeros(52), np.full(12, 40.0), np.zeros(16)])
        jump = S.backtest(y, None, horizon=12, season=4, models=[], extra={"same": lambda yh, xh, xf: np.tile(yh[-4:], 3)})
        self.assertLess(jump.band_coverage("gate"), 0.9)
        few = S.backtest(self.y[:80], self.x, horizon=12, season=4, max_origins=3, models=[], extra={"law": self.good})
        self.assertIsNone(few.band_coverage())
        self.assertNotIn("Made without each origin", few.summary())

    def test_table_and_blocks(self):
        bt = S.backtest(self.y[:80], self.x, horizon=12, season=4, models=[], extra={"law": self.good})
        self.assertEqual(list(bt.blocks), ["1-4", "5-8", "9-12"])
        t = bt.table().set_index("forecast")
        for c in ("mase", "mase_1-4", "mase_5-8", "mase_9-12", "mape", "mape_1-4", "wmape"):
            self.assertTrue(np.isfinite(t.loc["law", c]), c)
        e = np.abs(bt.preds["law"] - bt.actual)
        self.assertAlmostEqual(t.loc["law", "mase"], float(np.mean(e.mean(1) / bt.scale)))
        self.assertAlmostEqual(t.loc["law", "mape_5-8"], float(100 * np.mean(e[:, 4:8] / np.abs(bt.actual[:, 4:8]))))
        self.assertEqual(list(S.backtest(self.y[:80], self.x.iloc[:80], horizon=6, season=12, models=[], extra={"law": self.good},
                                         min_history=30).blocks), ["1-2", "3-4", "5-6"])

    def test_refusals(self):
        x = self.x.copy()
        x.loc[:9, "b"] = np.nan
        with self.assertRaisesRegex(ValueError, "missing values"):
            S.backtest(self.y[:80], x, horizon=12, season=4, models=[])
        with self.assertRaisesRegex(ValueError, "rows"):
            S.backtest(self.y[:80], self.x.iloc[:85], horizon=12, season=4, models=[])
        with self.assertRaisesRegex(ValueError, "unknown models"):
            S.backtest(self.y[:80], self.x, horizon=12, season=4, models=["prophet"])
        with self.assertRaisesRegex(ValueError, "no backtest origin"):
            S.backtest(self.y[:30], self.x.iloc[:42], horizon=12, season=4, models=[])
        bt = S.backtest(self.y[:80], self.x.iloc[:80], horizon=12, season=4, models=[], extra={"law": self.good})
        with self.assertRaisesRegex(ValueError, "no future rows"):                  # a backtest alone has no forecast
            bt.forecast()

    def test_scenario_beyond_the_history_is_named(self):
        x = self.x.copy()
        x.loc[85, "a"] = x["a"].iloc[:80].max() + 3 * x["a"].iloc[:80].std()
        bt = S.backtest(self.y[:80], x, horizon=12, season=4, models=[], extra={"law": self.good})
        self.assertEqual(bt.forecast()["outside"].tolist(), [""] * 5 + ["a"] + [""] * 6)
        self.assertIn("Scenario beyond the history: a in step 6", bt.summary())


class ColdReview(unittest.TestCase):
    """Round 8's cold review of tools/series.py: nine findings, each a probe that failed before its fix."""

    def setUp(self):
        self.y, self.x = quarterly()
        self.flat = lambda yh, xh, xf: np.repeat(float(np.mean(yh[-8:])), len(xf))

    def test_a_forecast_with_a_missing_step_is_not_a_candidate(self):
        def holed(yh, xh, xf):
            out = np.repeat(float(np.mean(yh[-8:])), len(xf))
            out[-1] = np.nan
            return out
        bt = S.backtest(self.y[:80], self.x, horizon=12, season=4, models=[], extra={"holed": holed})
        self.assertEqual(int(bt.table().set_index("forecast").loc["holed", "origins"]), 0)
        v = bt.verdict()
        self.assertIsNone(v["model"])                                   # not scored on the steps it did forecast
        self.assertEqual(v["ship"], "baseline")
        self.assertFalse(np.isnan(bt.forecast()["forecast"]).any())

    def test_driver_names_the_layouts_use_are_refused(self):
        for name in ("period", "y", "last_change", "a_at_origin"):
            with self.assertRaisesRegex(ValueError, "rename"):
                S.backtest(self.y[:80], self.x.rename(columns={"b": name}), horizon=12, season=4, models=[])
        twice = self.x.copy()
        twice.columns = ["a", "a"]
        with self.assertRaisesRegex(ValueError, "repeat"):
            S.backtest(self.y[:80], twice, horizon=12, season=4, models=[])

    def test_origins_labels_rule_and_lengths_are_checked_first(self):
        kw = dict(horizon=12, season=4, models=[], extra={"flat": self.flat})
        for bad in ([3], [0], [-5]):
            with self.assertRaisesRegex(ValueError, "origin"):
                S.backtest(self.y[:80], self.x, origins=bad, **kw)
        with self.assertRaisesRegex(ValueError, "labels"):
            S.backtest(self.y[:80], self.x, labels=list("abc"), **kw)
        with self.assertRaisesRegex(ValueError, "rule"):
            S.backtest(self.y[:80], self.x, rule="gatee", **kw)
        bt = S.backtest(self.y[:80], self.x, **kw)
        with self.assertRaisesRegex(ValueError, "rule"):
            bt.verdict("blend")
        with self.assertRaisesRegex(ValueError, "one per step"):         # no silent broadcast of a single number
            S.backtest(self.y[:80], self.x, horizon=12, season=4, models=[], extra={"one": lambda yh, xh, xf: [float(yh[-1])]})
        with self.assertRaisesRegex(ValueError, "no scale"):
            S.backtest(np.full(80, 7.0), self.x, **kw)
        with self.assertRaisesRegex(ValueError, "not drivers|drivers\\(\\) runs"):
            bt.drivers(names=["zz"])

    def test_period_for_the_history_alone_continues_its_cycle(self):          # met in two benchmark sessions
        q = np.tile([1, 2, 3, 4], 23)                                         # 92 rows
        a = S.backtest(self.y[:80], self.x, horizon=12, season=4, period=q[:80], models=[], extra={"flat": self.flat})
        b = S.backtest(self.y[:80], self.x, horizon=12, season=4, period=q, models=[], extra={"flat": self.flat})
        self.assertEqual(list(a.period), list(b.period))
        with self.assertRaisesRegex(ValueError, "does not repeat"):
            S.backtest(self.y[:80], self.x, horizon=12, season=4, period=np.arange(80), models=[], extra={"flat": self.flat})
        with self.assertRaisesRegex(ValueError, "one per row of X"):
            S.backtest(self.y[:80], self.x, horizon=12, season=4, period=q[:50], models=[], extra={"flat": self.flat})

    def test_texts_follow_the_horizon_and_the_step(self):
        bt = S.backtest(self.y[:80], self.x.iloc[:84], horizon=4, season=4, step=8, models=[], extra={"flat": self.flat})
        text = bt.summary()
        self.assertNotIn("closer than", text)                           # origins 8 apart, 4-step windows
        self.assertNotIn("12 periods", text)

    def test_to_dict_is_valid_json(self):
        import json
        bt = S.backtest(self.y[:80], self.x, horizon=12, season=4, models=[], extra={"flat": self.flat})
        d = json.loads(json.dumps(bt.to_dict(), allow_nan=False))
        self.assertEqual(len(d["preds"]["flat"]), len(bt.origins))
        self.assertEqual(len(d["preds"]["flat"][0]), 12)

    def test_constant_context_column_in_the_range_guard(self):
        import json
        ctx = pd.DataFrame({"x": np.linspace(0, 1, 50), "k": 3.0})
        r = G.feature_range(ctx, pd.DataFrame({"x": [0.5], "k": [4.0]}))
        self.assertFalse(r["ok"])
        self.assertIn("constant at 3", r["message"])
        self.assertIsNone(r["detail"]["k"]["max_excess_sd"])
        json.dumps(r, allow_nan=False)
        self.assertTrue(G.feature_range(ctx, pd.DataFrame({"x": [0.5], "k": [3.0]}))["ok"])


class Guards(unittest.TestCase):
    def test_feature_range_counts_distance_not_rows(self):
        ctx = pd.DataFrame({"x": np.linspace(0, 1, 100)})                            # SD about 0.29
        near = G.feature_range(ctx, pd.DataFrame({"x": [1.1]}))                       # one row, 0.3 SD past
        self.assertTrue(near["ok"])
        self.assertIn("close to it", near["message"])
        self.assertEqual(near["detail"]["x"]["rows_outside"], 1)
        far = G.feature_range(ctx, pd.DataFrame({"x": [0.5] * 11 + [2.0]}))          # one row in 12, 3.4 SD past
        self.assertFalse(far["ok"])
        self.assertEqual(far["detail"]["x"]["rows_far"], 1)
        self.assertTrue(G.feature_range(ctx, pd.DataFrame({"x": np.linspace(1.0, 1.2, 40)}))["ok"])   # all rows, a little
        bulk = G.feature_range(ctx, pd.DataFrame({"x": [0.5] * 998 + [2.0, 2.0]}))    # 2 far rows in 1,000: said, not stopped
        self.assertTrue(bulk["ok"])
        self.assertIn("not stopped", bulk["message"])
        self.assertFalse(G.feature_range(ctx, pd.DataFrame({"x": [0.5] * 980 + [2.0] * 20}))["ok"])   # 2 percent far

    def test_override_log_survives_a_read_only_folder(self):
        old = os.environ.get("KUMO_GUARD_LOG")
        try:
            os.environ["KUMO_GUARD_LOG"] = "/nonexistent-folder/overrides.jsonl"
            r = G.enforce(G.forecast_history(100), allow={"forecast_history": "test"})
            self.assertTrue(r["overridden"])
            self.assertIn("log_error", r)
            with tempfile.TemporaryDirectory() as d:
                os.environ["KUMO_GUARD_LOG"] = str(Path(d) / "log.jsonl")
                G.enforce(G.forecast_history(100), allow={"forecast_history": "test"})
                self.assertEqual(len((Path(d) / "log.jsonl").read_text().splitlines()), 1)
        finally:
            os.environ.pop("KUMO_GUARD_LOG", None)
            if old is not None:
                os.environ["KUMO_GUARD_LOG"] = old

    def test_a_model_of_your_own_passes_the_range_guard_with_the_backtests_reason(self):
        # 12 of 12 benchmark sessions that put their own Kumo Tabular layout in extra= met the guard and wrote an allow= by hand
        self.assertEqual(set(S.BACKTEST_RANGE), {"feature_range"})
        ctx = pd.DataFrame({"x": np.linspace(0, 1, 100)})
        far = G.feature_range(ctx, pd.DataFrame({"x": [0.5] * 11 + [2.0]}))          # one of 12 rows, 3.4 SD past
        with self.assertRaises(G.GuardError):
            G.enforce(dict(far))
        old = os.environ.get("KUMO_GUARD_LOG")
        try:
            with tempfile.TemporaryDirectory() as d:
                os.environ["KUMO_GUARD_LOG"] = str(Path(d) / "log.jsonl")
                out = G.enforce(dict(far), allow=S.BACKTEST_RANGE)
                self.assertTrue(out["overridden"])
                self.assertIn("series.backtest", out["reason"])
                self.assertIn("series.backtest", (Path(d) / "log.jsonl").read_text())   # the override is logged with its reason
        finally:
            os.environ.pop("KUMO_GUARD_LOG", None)
            if old is not None:
                os.environ["KUMO_GUARD_LOG"] = old


class Chronos2Arguments(unittest.TestCase):
    """Refused before any weights load: nothing is dropped or reordered silently."""

    def setUp(self):
        self.y = np.arange(60, dtype=float)
        self.xh = pd.DataFrame({"a": np.arange(60.0), "b": np.arange(60.0) * 2})
        self.xf = pd.DataFrame({"a": np.arange(60.0, 68.0), "b": np.arange(60.0, 68.0) * 2})

    def test_refusals(self):
        import forecast as F
        with self.assertRaisesRegex(ValueError, "x_future without x_hist"):
            F.chronos2(self.y, x_future=self.xf, horizon=8)
        with self.assertRaisesRegex(ValueError, "x_hist without x_future"):
            F.chronos2(self.y, x_hist=self.xh, horizon=8)
        with self.assertRaisesRegex(ValueError, "horizon=5"):
            F.chronos2(self.y, x_hist=self.xh, x_future=self.xf, horizon=5)
        with self.assertRaisesRegex(ValueError, "columns differ"):
            F.chronos2(self.y, x_hist=self.xh, x_future=self.xf.rename(columns={"b": "c"}))
        with self.assertRaisesRegex(ValueError, "rows"):
            F.chronos2(self.y, x_hist=self.xh.iloc[:50], x_future=self.xf)
        with self.assertRaisesRegex(ValueError, "missing values"):
            F.chronos2(self.y, x_hist=self.xh, x_future=self.xf.assign(a=np.nan))

    @unittest.skipUnless(WEIGHTS, "weights do not load")
    def test_columns_are_matched_by_name(self):
        import fitted as FT
        import forecast as F
        rng = np.random.default_rng(0)
        xh = pd.DataFrame({"a": rng.normal(size=60), "b": rng.normal(size=60)})
        xf = pd.DataFrame({"a": rng.normal(size=8) + 5, "b": rng.normal(size=8)})
        y = 10 + 2 * xh["a"].to_numpy() + rng.normal(0, 0.3, 60)
        one = F.median(F.chronos2(y, x_hist=xh, x_future=xf))
        note = [g for g in FT.LAST.guards if g["guard"] == "feature_range"][0]      # the path leaves the history's range
        self.assertFalse(note["ok"])
        self.assertIs(note["enforced"], False)
        two = F.median(F.chronos2(y, x_hist=xh, x_future=xf[["b", "a"]]))           # the same path, columns swapped
        np.testing.assert_allclose(one, two)


@unittest.skipUnless(WEIGHTS, "weights do not load")
class WithWeights(unittest.TestCase):
    def test_backtest_with_the_kumo_models(self):
        y, x = quarterly(n=60, seed=2)
        bt = S.backtest(y[:60], x.iloc[:72], horizon=12, season=4, size="small", max_origins=3,
                        models=["tabular_level", "tabular_change", "chronos2_cov"])
        t = bt.table().set_index("forecast")
        for m in ("tabular_level", "tabular_change", "chronos2_cov"):
            self.assertEqual(t.loc[m, "origins"], 3)
            self.assertTrue(np.isfinite(t.loc[m, "mase"]))
            self.assertTrue(0.0 <= t.loc[m, "cover80"] <= 1.0)
        self.assertLess(t.loc["tabular_level", "mase"], t.loc["naive", "mase"])     # a slope of 3 on a known driver
        out = bt.forecast()
        self.assertEqual(len(out), 12)
        self.assertIn("Verdict:", bt.summary())
        d = bt.drivers(model="chronos2_cov", placebo=0)
        self.assertEqual(d.loc[0, "driver"], "a")                                    # the driver that matters comes first
        self.assertGreater(d.loc[0, "response"], 0)

    def test_drivers_shock_down_at_the_edge_and_say_when_nothing_moved(self):
        y, x = quarterly(n=60, seed=2)
        x = x.iloc[:72].copy()
        x.loc[60:, "a"] = x["a"].iloc[:60].max()                       # the given path sits at the history's maximum
        x["k"] = 1.0                                                   # a column that never moves
        x["days"] = np.tile([90, 91, 92, 92], 18)                      # an integer column: shocked values are not whole (two sessions crashed here)
        bt = S.backtest(y[:60], x, horizon=12, season=4, max_origins=3, models=["chronos2_cov"])
        d = bt.drivers(placebo=0).set_index("driver")
        self.assertEqual(d.loc["a", "shock"], "down")
        self.assertGreater(d.loc["a", "moved_sd"], 0.5)
        self.assertGreater(d.loc["a", "response"], 0)                   # per +1 SD, whichever way it was shocked
        self.assertTrue(np.isnan(d.loc["k", "response"]))
        self.assertIn("no test", d.loc["k", "reading"])
        self.assertIn("days", d.index)
        self.assertTrue(np.isfinite(d.loc["days", "moved_sd"]))

    def test_forecast_report_says_when_no_win_is_shown(self):
        import forecast as F
        R = _skill_report()
        rng = np.random.default_rng(3)
        y = 100 + np.tile([4.0, -1.0, 0.0, -3.0], 20) + rng.normal(0, 3.0, 80)      # season and noise, nothing to learn
        F.chronos2(y, horizon=8)
        P = R.collect(None, budget="quick", season=4)
        text = " ".join(n["text"] for n in P["next"])
        self.assertIn("not shown to beat", text)
        self.assertIn("tools/series.py", text)

    def test_report_says_when_rows_look_time_ordered(self):
        import generators as GEN
        import tabular as T
        R = _skill_report()
        df = GEN.make_persistent_series(n=96, seed=1)
        fit = T.fit(df, ["q", "x1", "x2"], "y", task="regression", overrides={"q": "categorical"}, size="small")
        P = R.collect(fit, budget="quick")                           # not refused (K1-49): shuffled folds, and said so
        self.assertIn("random", P["accuracy"]["how"])
        self.assertIn("look time-ordered", P["headline"]["text"])
        self.assertEqual(P["next"][0]["level"], "check")
        self.assertIn("neighbours in time", P["next"][0]["text"])
        self.assertRegex(P["next"][0]["text"], r"or more\) and these folds are shuffled")     # one closing bracket, not two
        self.assertTrue(any(g["guard"] == "row_order" and not g["ok"] for g in P["guards"]))
        P = R.collect(fit, budget="quick", time=np.arange(len(df)))
        self.assertIn("time-ordered", P["accuracy"]["how"])
        self.assertIn("fold 3", str(P["effects"]))                    # effects from the latest fold, not the oldest
        self.assertIn("These folds are time-ordered", P["next"][0]["text"])
        self.assertNotIn("look time-ordered", P["headline"]["text"])
        P = R.collect(fit, budget="quick", time=False)                # the caller's word: exchangeable
        self.assertIn("random", P["accuracy"]["how"])
        self.assertNotIn("look time-ordered", P["headline"]["text"])
        self.assertTrue(any(g["guard"] == "row_order" and g["ok"] for g in P["guards"]))
        with self.assertRaisesRegex(ValueError, "time_folds"):
            R.collect(fit, budget="quick", time=np.arange(len(df)), time_folds="expaning")
        P2 = R.collect(fit, budget="quick", time=np.arange(len(df)), time_folds="recent")
        self.assertIn("later half", P2["accuracy"]["how"])
        self.assertTrue(all(f["train"] >= len(df) // 2 for f in P2["accuracy"]["folds"]))


if __name__ == "__main__":
    unittest.main()
