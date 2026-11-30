"""The promoter's rules: a raised arm or a missing metric never counts as evidence.

python -m unittest discover -s .specs/kumo/harness/tests -p 'test_promote.py' -v
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import promote  # noqa: E402


def rec(arm, seed, error=None, **metrics):
    return {"arm": {"name": arm}, "cell": {"seed": seed}, "metrics": metrics, "error": error}


class Threshold(unittest.TestCase):
    rule = {"type": "threshold", "arm": "golden", "metric": "share", "op": "ge", "value": 0.5}

    def test_undefined_cell_is_dropped_not_failed(self):
        recs = [rec("golden", s, share=0.9) for s in range(9)] + [rec("golden", 9, share=None)]
        outcome, detail = promote.evaluate(self.rule, recs)
        self.assertEqual(outcome, "pass")
        self.assertEqual(len(detail["missing_cells"]), 1)

    def test_mostly_missing_is_untested(self):
        recs = [rec("golden", 0, share=0.9)] + [rec("golden", s, share=None) for s in range(1, 4)]
        self.assertEqual(promote.evaluate(self.rule, recs)[0], "untested")

    def test_raised_arm_is_untested(self):
        recs = [rec("golden", 0, share=0.1), rec("golden", 1, error="ImportError: pyg_lib")]
        outcome, detail = promote.evaluate(self.rule, recs)
        self.assertEqual(outcome, "untested")
        self.assertIn("raised", detail["reason"])


class AllTrue(unittest.TestCase):
    rule = {"type": "all_true", "arm": "relational", "metric": "flag"}

    def test_metric_never_measured_is_untested(self):     # e.g. a device probe on a CPU run
        recs = [rec("relational", s) for s in range(3)]
        self.assertEqual(promote.evaluate(self.rule, recs)[0], "untested")

    def test_false_fails_true_passes(self):
        self.assertEqual(promote.evaluate(self.rule, [rec("relational", 0, flag=True),
                                                      rec("relational", 1, flag=False)])[0], "fail")
        self.assertEqual(promote.evaluate(self.rule, [rec("relational", 0, flag=True)])[0], "pass")


class Beats(unittest.TestCase):
    rule = {"type": "beats", "a": "kumo", "b": "base", "metric": "rmse", "direction": "min"}

    def pairs(self, deltas):
        return [r for s, d in enumerate(deltas) for r in (rec("kumo", s, rmse=1.0 + d), rec("base", s, rmse=1.0))]

    def test_clear_win_and_loss(self):
        self.assertEqual(promote.evaluate(self.rule, self.pairs([-0.1, -0.12, -0.09, -0.11]))[0], "pass")
        self.assertEqual(promote.evaluate(self.rule, self.pairs([0.1, 0.12, 0.09, 0.11]))[0], "fail")

    def test_split_is_mixed_and_noise_is_untested(self):
        self.assertEqual(promote.evaluate(self.rule, self.pairs([-0.1, 0.1, -0.1, 0.1]))[0], "mixed")
        outcome, detail = promote.evaluate(self.rule, self.pairs([-0.01] * 9 + [0.5]))   # 9/10 wins, one big loss
        self.assertEqual(outcome, "untested")
        self.assertIn("inconclusive", detail["reason"])

    def test_raised_arm_is_untested_not_a_loss(self):
        recs = self.pairs([-0.1, -0.1, -0.1]) + [rec("kumo", 3, error="ImportError: pyg_lib"), rec("base", 3, rmse=1.0)]
        self.assertEqual(promote.evaluate(self.rule, recs)[0], "untested")


class Multiplicity(unittest.TestCase):
    """p-values per check and the Benjamini-Hochberg gate (grill round 5, finding 16)."""

    def pairs(self, deltas):
        return [r for s, d in enumerate(deltas) for r in (rec("kumo", s, rmse=1.0 + d), rec("base", s, rmse=1.0))]

    def test_beats_p_is_a_paired_t(self):
        rule = {"type": "beats", "a": "kumo", "b": "base", "metric": "rmse", "direction": "min"}
        pv = promote.p_values(rule, self.pairs([-0.1, -0.12, -0.09, -0.11, -0.1]))
        self.assertLess(pv["p_pass"], 1e-4)
        self.assertGreater(pv["p_fail"], 0.99)
        self.assertEqual(pv["test"], "paired t")

    def test_bh_and_holm(self):
        ps = [0.001, 0.008, 0.039, 0.041, 0.6]
        q = promote.bh_adjust(ps)
        self.assertAlmostEqual(q[0], 0.005)
        self.assertAlmostEqual(q[2], 0.05125)          # 0.041 * 5 / 4 carried down to 0.039's rank
        self.assertEqual(promote.holm_reject(ps), [True, True, False, False, False])

    def test_small_margin_pass_is_gated(self):
        """A pass at about 2 SE on 10 cells (two-sided t p near 0.08) does not survive q = 0.05."""
        rule = {"type": "beats", "a": "kumo", "b": "base", "metric": "rmse", "direction": "min"}
        d = [-0.007 + 0.01 * (1 if i % 2 else -1) for i in range(10)]      # t = 2.1 on 9 df
        recs = self.pairs(d)
        out, det = promote.evaluate(rule, recs)
        self.assertEqual(out, "pass")                  # the 2-SE rule alone passes it
        items = [{"outcome": out, "detail": det, "pv": promote.p_values(rule, recs)}]
        changed = promote.gate(items)
        self.assertEqual(items[0]["outcome"], "untested")
        self.assertEqual(len(changed), 1)
        self.assertIn("Benjamini-Hochberg", items[0]["detail"]["reason"])

    def test_strong_pass_survives_and_records_q(self):
        rule = {"type": "beats", "a": "kumo", "b": "base", "metric": "rmse", "direction": "min"}
        recs = self.pairs([-0.1, -0.12, -0.09, -0.11, -0.1, -0.08, -0.13])
        out, det = promote.evaluate(rule, recs)
        items = [{"outcome": out, "detail": det, "pv": promote.p_values(rule, recs)}]
        promote.gate(items)
        self.assertEqual(items[0]["outcome"], "pass")
        self.assertLess(items[0]["detail"]["q_bh"], 0.001)

    def test_threshold_tests(self):
        rates = [rec("arm", s, share=1.0) for s in range(10)]          # rates that equal 1.0 are not yes/no
        pv = promote.p_values({"type": "threshold", "arm": "arm", "metric": "share", "op": "ge", "value": 0.9}, rates)
        self.assertEqual(pv["test"], "one-sample t")
        self.assertAlmostEqual(pv["p_pass"], 0.5 ** 10)                # identical values: a sign test
        yes = [rec("arm", s, flag=True) for s in range(10)]
        pv = promote.p_values({"type": "threshold", "arm": "arm", "metric": "flag", "op": "gt", "value": 0.5}, yes)
        self.assertEqual(pv["test"], "exact binomial")
        self.assertAlmostEqual(pv["p_pass"], 0.5 ** 10)
        pv = promote.p_values({"type": "threshold", "arm": "arm", "metric": "flag", "op": "ge", "value": 0.9}, yes)
        self.assertAlmostEqual(pv["p_pass"], 0.9 ** 10)                # 10 of 10 cannot show a 90% rate
        every = {"type": "threshold", "arm": "arm", "metric": "share", "op": "ge", "value": 0.5, "agg": "min"}
        self.assertEqual(promote.p_values(every, rates)["test"], "sign test, every cell held")
        broken = rates[:9] + [rec("arm", 9, share=0.1)]
        self.assertIsNone(promote.p_values(every, broken))              # a counterexample needs no correction

    def test_review_fixes(self):                   # round-6 cold review: items 4, 5 and 8
        same = [rec("arm", s, share=0.05) for s in range(3)]           # rounding left se near 1e-17 here
        pv = promote.p_values({"type": "threshold", "arm": "arm", "metric": "share", "op": "le", "value": 0.1}, same)
        self.assertAlmostEqual(pv["p_pass"], 0.5 ** 3)
        some = {"type": "threshold", "arm": "arm", "metric": "share", "op": "gt", "value": 0, "agg": "max"}
        self.assertIsNone(promote.p_values(some, [rec("arm", s, share=v) for s, v in enumerate([0, 0, 0.2])]))
        every = {"type": "threshold", "arm": "arm", "metric": "share", "op": "ge", "value": 0.05, "agg": "min"}
        self.assertEqual(promote.p_values(every, [rec("arm", s, share=v) for s, v in enumerate([0.1, 0.2, 0.3])])["test"],
                         "sign test, every cell held")
        yes = [rec("arm", s, flag=True) for s in range(10)]
        all_yes = {"type": "threshold", "arm": "arm", "metric": "flag", "op": "ge", "value": 1.0}
        self.assertAlmostEqual(promote.p_values(all_yes, yes)["p_pass"], 0.5 ** 10)
        nan = [rec("arm", s, share=0.2 + 0.01 * s) for s in range(9)] + [rec("arm", 9, share=float("nan"))]
        rule = {"type": "threshold", "arm": "arm", "metric": "share", "op": "ge", "value": 0.1}
        self.assertEqual(promote.evaluate(rule, nan)[0], "pass")
        self.assertEqual(promote.p_values(rule, nan)["n"], 9)

    def test_within_is_tost(self):
        rule = {"type": "within", "a": "kumo", "b": "base", "metric": "rmse", "tol": 0.02}
        tight = promote.p_values(rule, self.pairs([0.001, -0.002, 0.0, 0.002, -0.001, 0.001]))
        self.assertLess(tight["p_pass"], 0.001)
        loose = promote.p_values(rule, self.pairs([0.0] * 9 + [0.09]))
        self.assertGreater(loose["p_pass"], 0.05)                      # one big miss: not shown equivalent


if __name__ == "__main__":
    unittest.main()
