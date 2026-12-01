"""End-to-end check of lib/kumo_exp.py and bin/kumo-exp without Kumo installed: a fake
TrainingResult and Kumo run directory stand in for a real fit. Run: python3 tests/test_kumo_exp.py"""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "lib"))


class FakePlan:
    def as_json(self):
        return json.dumps({"training_job": {"num_experiments": 1, "tune_metric": "auroc"}})


class FakeResult:
    def __init__(self, bundle_dir, auroc):
        self.metrics = {"val": {"auroc": auroc, "ap": 0.4, "calibration": float("nan")},
                        "test": {"auroc": auroc - 0.02}}
        self.bundle_dir = bundle_dir


def fake_kumo_run(root: Path) -> Path:
    automl = root / "run" / "automl"
    (automl / "version_0").mkdir(parents=True)
    (automl / "auto_train_progress.json").write_text(json.dumps({"trial_progress": {}}))
    (automl / "best_trainer.json").write_text(json.dumps({"trial": "version_0"}))
    (automl / "version_0" / "val_result.csv").write_text("auroc\n0.81\n")
    (automl / "version_0" / "model_plan.json").write_text("{}")
    (root / "run" / "bundle").mkdir()
    return root / "run" / "bundle"


def cli(*args, env):
    return subprocess.run([sys.executable, str(ROOT / "bin" / "kumo-exp"), *args],
                          capture_output=True, text=True, env=env, check=True).stdout


def test_end_to_end():
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp).resolve()  # macOS: /var -> /private/var
        env = dict(os.environ, KUMO_EXP_ROOT=str(tmp / "experiments"),
                   KUMO_SCRATCH=str(tmp / "scratch"), KUMO_ARTIFACTS=str(tmp / "artifacts"))
        os.environ.update(env)
        (tmp / "experiments").mkdir()
        assert "E001-demo" in cli("new", "demo", "--title", "Demo", env=env)
        assert "E002-other" in cli("new", "other", env=env)
        (tmp / "data").mkdir()
        (tmp / "data" / "t.csv").write_text("a,b\n1,2\n")

        import kumo_exp
        proto = {"query": "PREDICT x FOR EACH y", "prediction_time": "2025-06-30"}
        with kumo_exp.Run("E001", label="baseline", protocol=proto, data=tmp / "data") as run:
            assert run.scratch.is_dir() and str(run.scratch).startswith(str(tmp / "scratch"))
            run.record_training(FakeResult(fake_kumo_run(tmp / "k1"), 0.80), plan=FakePlan())
            run.note(f"bundle copied to {Path.home() / 'kumo-bundle'}")
        text = (run.dir / "run.json").read_text()
        assert "bundle copied to ~/kumo-bundle" in text and str(Path.home()) not in text  # the repo is public
        rec = json.loads(text)
        assert rec["status"] == "ok" and rec["metrics"]["val.auroc"] == 0.80
        assert "val.calibration" in rec["metrics_unavailable"]          # NaN is unavailable, not 0
        assert rec["selection"] == {"trial": "version_0"}
        assert "evidence/automl/version_0/val_result.csv" in rec["evidence"]
        assert json.loads((run.dir / "plan.json").read_text())["training_job"]["num_experiments"] == 1
        assert rec["data"]["files"] == 1 and rec["protocol_fingerprint"]

        with kumo_exp.Run("E001", label="wide", protocol=proto, data=tmp / "data") as run2:
            run2.record_training(FakeResult(fake_kumo_run(tmp / "k2"), 0.83))
        try:
            with kumo_exp.Run("E001", label="broken", protocol=proto):
                raise RuntimeError("fit exploded")
        except RuntimeError:
            pass
        failed = json.loads(next((tmp / "experiments").glob("E001-*/runs/*broken/run.json")).read_text())
        assert failed["status"] == "failed" and "fit exploded" in failed["error"]

        out = cli("compare", "E001", env=env)
        assert "0.83 *" in out and "val.auroc ↑" in out            # best marked, direction known
        assert "test.auroc" in out.split("test metrics hidden")[1]   # test hidden by default
        assert "WARNING" not in out                                 # same protocol and data
        assert "test.auroc" in cli("compare", "E001", "--all", env=env).splitlines()[0]

        with kumo_exp.Run("E001", label="other-proto", protocol={**proto, "prediction_time": "2025-01-01"}) as r3:
            r3.record_metrics({"val": {"auroc": 0.9}})
        assert "different protocols" in cli("compare", "E001", env=env)

        assert "fit exploded" in cli("show", "E001", env=env)
        assert "1/0" not in cli("list", env=env) and "3/4" in cli("list", env=env)
        cli("index", env=env)
        assert "E001" in (tmp / "experiments" / "INDEX.md").read_text()

        assert kumo_exp.direction("val_rmse") == "min" and kumo_exp.direction("precision@10") == "max"
        assert kumo_exp.direction("val.mape") == "min" and kumo_exp.direction("val.lr") is None
        assert kumo_exp.is_test_metric("test_refit_auroc") and not kumo_exp.is_test_metric("val.auroc")


if __name__ == "__main__":
    test_end_to_end()
    print("ok")
