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


if __name__ == "__main__":
    unittest.main()
