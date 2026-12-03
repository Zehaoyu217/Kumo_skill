"""Every guard: plant the trap, see it fire; give the clean input, see it pass.

python -m unittest discover -s .specs/kumo/harness/tests -v
"""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

TOOLS = Path(__file__).resolve().parents[4] / "skills" / "kumo" / "tools"
sys.path.insert(0, str(TOOLS))
import guards as G  # noqa: E402


class Traps(unittest.TestCase):
    def fires(self, result, claim=...):
        self.assertFalse(result["ok"], result)
        self.assertIn(result["guard"], G.ALL)
        if claim is not ...:
            self.assertEqual(result["claim"], claim)

    def test_forecast_history(self):
        self.fires(G.forecast_history(400), "route-forecast-512")
        self.assertTrue(G.forecast_history(512)["ok"])

    def test_forecast_future_covariates(self):
        self.fires(G.forecast_future_covariates(2), "route-forecast-nofuture")
        self.assertTrue(G.forecast_future_covariates(0)["ok"])

    def test_retrieval_inactive(self):
        self.fires(G.retrieval_inactive(0.7, 560, 13), "fc-darr")          # needs 584
        self.assertTrue(G.retrieval_inactive(0.7, 584, 13)["ok"])
        self.fires(G.retrieval_inactive(0.7, 600, 100), "fc-darr")         # needs 612
        self.assertTrue(G.retrieval_inactive(1.0, 520, 13)["ok"])          # no retrieval asked

    def test_seeded(self):
        self.fires(G.seeded(None, "classification"), "api-class-order")
        self.assertTrue(G.seeded(7, "classification")["ok"])
        self.fires(G.seeded(None, "regression"), "tab-seed-moves-rows")      # regression rows move too
        self.assertTrue(G.seeded(0, "regression")["ok"])

    def test_forecast_nan(self):
        y = np.arange(600, dtype=float)
        self.assertTrue(G.forecast_nan(y)["ok"])
        y[-3] = np.nan
        self.fires(G.forecast_nan(y), "fc-nan-zero")
        y = np.arange(600, dtype=float)
        y[10] = np.nan                                                       # outside the last 512 rows
        self.assertTrue(G.forecast_nan(y)["ok"])

    def test_feature_range(self):
        import pandas as pd
        ctx = pd.DataFrame({"x": np.linspace(0, 1, 100), "c": ["a", "b"] * 50})
        inside = pd.DataFrame({"x": np.linspace(0.1, 0.9, 40), "c": "a"})
        self.assertTrue(G.feature_range(ctx, inside)["ok"])
        r = G.feature_range(ctx, inside.assign(x=np.linspace(0.5, 1.6, 40)))  # about half beyond the max
        self.fires(r, "tab-range-cap")
        self.assertIn("x:", r["message"])
        one = inside.assign(x=[1.2] + [0.5] * 39)                             # one row 0.7 SD beyond: passes
        self.assertTrue(G.feature_range(ctx, one)["ok"])
        self.fires(G.feature_range(ctx, one, max_sd=0.0), "tab-range-cap")    # any excess, when asked
        far = inside.assign(x=[2.0] + [0.5] * 39)                             # one row 3.4 SD beyond: one is enough
        self.fires(G.feature_range(ctx, far), "tab-range-cap")

    def test_prob_by_label(self):
        cols = ["1", "0"]
        self.fires(G.prob_by_label(1, cols), "api-class-order")             # positional
        self.fires(G.prob_by_label("yes", cols), "api-class-order")         # unknown label
        self.assertTrue(G.prob_by_label("1", cols)["ok"])

    def test_undated_table_columns(self):
        tables = {"vendors": {"time_column": None, "primary_key": "vendor_id"},
                  "incidents": {"time_column": "opened_at", "primary_key": "incident_id", "keys": ["vendor_id"]}}
        planted = {"vendor_id": "vendors", "current_risk_rating": "vendors", "severity": "incidents"}
        r = G.undated_table_columns(planted, tables)
        self.fires(r, "leak-static-table")
        self.assertIn("vendors.current_risk_rating", r["message"])
        self.assertTrue(G.undated_table_columns(planted, tables,
                                                {"current_risk_rating": "test"})["ok"])
        self.assertTrue(G.undated_table_columns({"vendors.vendor_id": "vendors"}, tables)["ok"])

    def test_level_target(self):
        ctx = np.linspace(4.0, 5.0, 100)                                    # log revenue, trending up
        self.fires(G.level_target(ctx, np.linspace(5.01, 5.2, 16)), "tab-growth-not-level")
        self.assertTrue(G.level_target(np.random.default_rng(0).normal(0, 1, 500), [0.1, -0.3])["ok"])

    def test_baseline_present(self):
        self.fires(G.baseline_present({"auroc": 0.8}, None))
        self.fires(G.baseline_present({"auroc": 0.8}, {"auroc": 0.75}, "aaa", "bbb"))
        self.fires(G.baseline_present({"auroc": 0.8}, {"auroc": 0.75}))              # no fingerprints
        self.assertTrue(G.baseline_present({"auroc": 0.8}, {"auroc": 0.75}, "aaa", "aaa")["ok"])

    def test_scenario_sign(self):
        self.fires(G.scenario_sign("ctx1", set()), "tab-sensitivity-sign")
        self.assertTrue(G.scenario_sign("ctx1", {"ctx1"})["ok"])

    def test_explain_egress(self):
        env = {"KUMO_RELATIONAL_EXPLAIN_LLM_API_KEY": "sk-test"}
        self.fires(G.explain_egress(True, env))
        self.fires(G.explain_egress({"skip_summary": False}, env))
        self.assertTrue(G.explain_egress({"skip_summary": True}, env)["ok"])
        self.assertTrue(G.explain_egress(True, {})["ok"])                   # no key, nothing leaves

    def test_pql_syntax(self):
        self.fires(G.pql_syntax("PREDICT FOR EACH vendors.vendor_id"), "api-pql-grammar")
        self.assertTrue(G.pql_syntax(
            "PREDICT COUNT(incidents.*, 0, 90, days) > 0 FOR EACH vendors.vendor_id")["ok"])

    def test_row_order(self):
        rng = np.random.default_rng(1)
        n = 80
        walk = pd.DataFrame({"rate": np.cumsum(rng.normal(size=n)), "vol": 20 + np.cumsum(rng.normal(size=n)),
                             "ret": rng.normal(size=n), "y": np.cumsum(rng.normal(size=n))})
        self.fires(G.row_order(walk), "rep-real-order-guard-fires")                # a series, no time order given
        self.assertTrue(G.row_order(walk, time=np.arange(n))["ok"])                 # the order was given
        self.assertTrue(G.row_order(walk.sample(frac=1.0, random_state=0))["ok"])   # the same rows, shuffled
        self.assertTrue(G.row_order(walk.iloc[:10])["ok"])                          # too few rows to tell

    def test_every_guard_has_a_test(self):
        tested = {n[len("test_"):] for n in dir(self) if n.startswith("test_")}
        self.assertEqual(set(G.ALL) - tested, set())


class Enforcement(unittest.TestCase):
    def test_raise_override_and_log(self):
        bad = G.forecast_history(10)
        with self.assertRaises(G.GuardError):
            G.enforce(bad)
        with tempfile.TemporaryDirectory() as d:
            log = Path(d) / "overrides.jsonl"
            os.environ["KUMO_GUARD_LOG"] = str(log)
            try:
                G.enforce(bad, allow={"forecast_history": "unit test"})
                G.enforce(bad, allow=["forecast_history"])
            finally:
                os.environ.pop("KUMO_GUARD_LOG")
            entries = [json.loads(x) for x in log.read_text().splitlines()]
        self.assertEqual([e["reason"] for e in entries], ["unit test", None])
        self.assertTrue(all(e["guard"] == "forecast_history" for e in entries))

    def test_probabilities_object_refuses_position(self):
        import tabular as T
        p = T.Probabilities(pd.DataFrame({"1": [0.2, 0.9], "0": [0.8, 0.1]}))
        np.testing.assert_allclose(p["1"], [0.2, 0.9])
        with self.assertRaises(G.GuardError):
            p[0]
        self.assertEqual(list(p.to_pandas().columns), ["0", "1"])


if __name__ == "__main__":
    unittest.main()
