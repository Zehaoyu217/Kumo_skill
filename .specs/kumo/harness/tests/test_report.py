"""tools/report.py and fitted.save/load against real (cached) weights on small data: the report writes every
tabular section or names the gap, the monitor passes a clean batch and alerts on a shifted one, and a saved Fit
rebuilds to the same predictions. Skips if the weights cannot load.

python -m unittest discover -s .specs/kumo/harness/tests -p 'test_report.py' -v
"""
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[4]
TOOLS = ROOT / "skills" / "kumo" / "tools"
sys.path.insert(0, str(TOOLS))


def _skill_report():
    """The skill's tools/report.py under its own name: the harness has a report.py of its own (RESULTS.md)."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("kumo_skill_report", TOOLS / "report.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

try:
    import torch
    torch.set_num_threads(2)
    import sdm
    sdm.models.KumoTabular(task="regression", size="small")
    WEIGHTS = True
except Exception:  # noqa: BLE001
    WEIGHTS = False


def rows(rng, n, shift=0.0, new_level=False):
    f = pd.DataFrame({"a": rng.normal(shift, 1, n), "b": rng.normal(size=n), "c": rng.choice(list("pqr"), n)})
    if new_level:
        f.loc[f.index[: n // 4], "c"] = "zz"
    f["y"] = f.a - f.b + (f.c == "q") + rng.normal(0, 0.3, n)
    return f


@unittest.skipUnless(WEIGHTS, "weights do not load")
class Report(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import tabular as T
        cls.rng = np.random.default_rng(11)
        cls.ctx = rows(cls.rng, 400)
        cls.fit = T.fit(cls.ctx, ["a", "b", "c"], "y", task="regression", size="small", num_estimators=1)
        cls.dir = Path(tempfile.mkdtemp(prefix="kumo_report_test_"))

    def test_sections_or_gaps(self):
        R = _skill_report()
        P = R.collect(self.fit, query=rows(self.rng, 100), budget="quick")
        gaps = {g["section"] for g in P["gaps"]}
        for key in ("identity", "accuracy", "importance", "effects", "calibration", "segments", "shift", "query",
                    "processing", "knobs", "next", "profile", "guards", "provenance"):
            self.assertTrue(key in P or key in gaps, key)
        self.assertIn("Kumo", P["accuracy"]["overall"])
        self.assertEqual(P["processing"]["members"], 1)
        page = R.render(P, self.dir / "r.html").read_text()
        for ident, body in re.findall(r'<script type="application/json" id="([^"]+)">\n(.*?)\n</script>', page, re.S):
            json.loads(body)                                       # every island parses

    def test_monitor_clean_and_shifted(self):
        R = _skill_report()
        prof = R.collect(self.fit, budget="quick")["profile"]
        clean = R.monitor(prof, rows(self.rng, 300), fit=self.fit)
        self.assertEqual(clean["status"], "ok", clean["alerts"])
        self.assertLess(clean["golden_max_change"], 1e-4)           # same weights, code and device
        bad = R.monitor(prof, rows(self.rng, 300, shift=2.0, new_level=True), fit=self.fit)
        self.assertEqual(bad["status"], "alert")
        flags = {r["feature"]: r["flags"] for r in bad["features"]}
        self.assertIn("unseen levels", flags["c"])
        self.assertTrue({"drift", "far outside range"} & set(flags["a"]))

    def test_panel_ridge_per_group(self):          # round-6 cold review, item 1: NaN on early time folds
        import tabular as T
        R = _skill_report()
        rng = np.random.default_rng(5)
        n_g, n_t = 4, 40
        panel = pd.DataFrame({"g": np.repeat([f"G{i}" for i in range(n_g)], n_t), "t": np.tile(np.arange(n_t), n_g),
                              "x": rng.normal(size=n_g * n_t)})
        slope = panel["g"].map({"G0": 1.0, "G1": -1.0, "G2": 2.0, "G3": 0.5})
        panel["y"] = slope * panel["x"] + rng.normal(0, 0.2, len(panel))
        fit = T.fit(panel, ["g", "x"], "y", task="regression", overrides={"g": "categorical"}, size="small",
                    num_estimators=1)
        with self.assertRaises(ValueError):                 # t is not a feature: the values must be passed
            R.collect(fit, time="t", groups="g", budget="quick")
        P = R.collect(fit, time=panel["t"].to_numpy(), groups="g", budget="quick")
        per = P["accuracy"]["overall"]["ridge per group"]
        self.assertTrue(np.isfinite(per["mae"]))
        self.assertLess(per["mae"], P["accuracy"]["overall"]["ridge"]["mae"])      # slopes differ by group

    def test_missing_columns_by_fold(self):        # blind agent V (round 6): a column empty in the first time fold
        import tabular as T
        R = _skill_report()
        rng = np.random.default_rng(9)
        d = rows(rng, 400)
        d["late"] = rng.normal(size=400)
        d.loc[:139, "late"] = np.nan                          # unknown in the earliest rows, as a second assessment
        d.loc[rng.choice(np.arange(140, 400), 30, replace=False), "late"] = np.nan
        fit = T.fit(d, ["a", "b", "c", "late"], "y", task="regression", size="small", num_estimators=1)
        P = R.collect(fit, time=np.arange(400), budget="quick")
        gaps = {g["section"]: g["reason"] for g in P["gaps"]}
        self.assertNotIn("segments", gaps)
        for f in P["accuracy"]["folds"]:
            self.assertNotIn("baseline_error", f)
            self.assertIn("gradient boosting", f["models"])

    def test_save_load_rebuilds(self):
        import fitted as FT
        q = rows(self.rng, 50)
        path = self.fit.save(self.dir / "m.fit")
        again = FT.load(path)
        a = self.fit.predict(q)["q500"].to_numpy()
        b = again.predict(q)["q500"].to_numpy()
        self.assertEqual(float(np.max(np.abs(a - b))), 0.0)


if __name__ == "__main__":
    unittest.main()
