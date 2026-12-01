"""kumo_exp: a thin, file-based record of Kumo Engine experiment runs.

One experiment is one folder, experiments/E###-slug/ (PLAN.md, RESULT.md, runs/).
One run is runs/<run_id>/run.json plus small evidence files copied out of the Kumo
run directory: best_trainer.json, per-trial model_plan.json and val_result.csv,
auto_train_progress.json. Everything is plain JSON/CSV, so grep and git diff work.

From a run script:

    from kumo_exp import Run
    with Run("E001", label="baseline", data=os.environ["KUMO_DATA"] + "/adventureworks",
             protocol={"query": QUERY, "prediction_time": "2025-06-30"}) as run:
        kumo.engine.configure(scratch_dir=run.scratch)
        ...
        result = trainer.fit(training_table, snapshot=snapshot)
        run.record_training(result, plan=model_plan)

From a notebook: run = Run(...); ...; run.finish(). A run that raises inside the
`with` block is still written, with status "failed" and the traceback.
Standard library only; works on Python 3.9+.
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import importlib.metadata as _md
import json
import math
import os
import platform
import re
import shutil
import subprocess
import sys
import time
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EVIDENCE_NAMES = ("best_trainer.json", "auto_train_progress.json", "model_plan.json", "val_result.csv")
EVIDENCE_MAX_BYTES = 5_000_000


def _env_path(name: str, default: str) -> Path:
    return Path(os.path.expanduser(os.environ.get(name, default))).resolve()


def _main_checkout() -> Path:
    """The main checkout, whose data/ and artifacts/ every git worktree shares: the folder above git's common dir."""
    try:
        common = subprocess.run(["git", "rev-parse", "--git-common-dir"], cwd=ROOT, capture_output=True,
                                text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return ROOT
    return (ROOT / common).resolve().parent if common else ROOT


def tidy_home(text: str) -> str:
    """The home folder written as ~ in everything committed (run.json, plan.json, evidence): the repo is public."""
    return re.sub(re.escape(str(Path.home())) + r"(?![\w.-])", "~", text)


def experiments_root() -> Path:
    return _env_path("KUMO_EXP_ROOT", str(ROOT / "experiments"))


def scratch_root() -> Path:
    return _env_path("KUMO_SCRATCH", "~/.cache/kumo-skill/scratch")


def artifacts_root() -> Path:
    env = os.environ.get("KUMO_ARTIFACTS")  # else artifacts/ in the main checkout, as kumo.env sets it
    return Path(os.path.expanduser(env)).resolve() if env else _main_checkout() / "artifacts"


def find_experiment(exp_id: str) -> Path:
    """'E001' or 'E001-some-slug' -> experiments/E001-some-slug/ (exactly one match)."""
    key = exp_id.split("-")[0].upper()
    hits = sorted(p for p in experiments_root().glob(f"{key}-*") if p.is_dir())
    if len(hits) != 1:
        raise FileNotFoundError(f"expected one experiment folder for {key} under "
                                f"{experiments_root()}, found {len(hits)}; run bin/kumo-exp new <slug>")
    return hits[0]


def flatten_metrics(obj, prefix: str = "") -> dict:
    """Nested metrics -> {'val.auroc': 0.81}. Non-finite or non-numeric values are dropped
    here and listed by the caller as unavailable: missing is not zero."""
    out = {}
    if hasattr(obj, "items"):
        for k, v in obj.items():
            out.update(flatten_metrics(v, f"{prefix}{k}."))
        return out
    key = prefix[:-1]
    try:
        value = float(obj)
    except (TypeError, ValueError):
        return {key: None}
    return {key: value if math.isfinite(value) else None}


def data_fingerprint(path) -> dict:
    """Cheap identity for an input folder or file: names, sizes and mtimes (not contents)."""
    p = Path(os.path.expanduser(str(path))).resolve()
    files = [p] if p.is_file() else sorted(f for f in p.rglob("*") if f.is_file())
    h = hashlib.sha256()
    total = 0
    for f in files:
        st = f.stat()
        total += st.st_size
        h.update(f"{f.relative_to(p.parent if p.is_file() else p)}|{st.st_size}|{int(st.st_mtime)}\n".encode())
    return {"path": str(p), "files": len(files), "bytes": total, "fingerprint": h.hexdigest()[:16]}


def protocol_fingerprint(protocol: dict | None) -> str | None:
    if not protocol:
        return None
    blob = json.dumps(protocol, sort_keys=True, default=str).encode()
    return hashlib.sha256(blob).hexdigest()[:12]


def _version(dist: str):
    try:
        return _md.version(dist)
    except _md.PackageNotFoundError:
        return None


def _git(*args):
    try:
        return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True,
                              text=True, timeout=10).stdout.strip() or None
    except (OSError, subprocess.SubprocessError):
        return None


def capture_env() -> dict:
    device = None
    if "torch" in sys.modules or _version("torch"):
        try:
            import torch
            device = ("cuda" if torch.cuda.is_available()
                      else "mps" if torch.backends.mps.is_available() else "cpu")
        except Exception as error:  # a broken torch install is itself evidence
            device = f"unavailable: {error}"
    skill = ROOT / ".claude/skills/kumo-data-science/SKILL.md"
    build = re.search(r"SKILL-BUILD: ([\w.-]+)", skill.read_text()) if skill.exists() else None
    build_json = Path(os.path.expanduser(os.environ.get("KUMO_CACHE", "~/.cache/kumo-skill"))) / "BUILD.json"
    return {
        "python": platform.python_version(), "platform": platform.platform(),
        "machine": platform.machine(), "device": device,
        "kumo_engine": _version("kumo-engine"), "torch": _version("torch"),
        "torch_geometric": _version("torch-geometric"),
        "engine_build": json.loads(build_json.read_text()) if build_json.exists() else None,
        "skill_build": build.group(1) if build else None,
        "repo_commit": _git("rev-parse", "--short", "HEAD"),
        "repo_dirty": bool(_git("status", "--porcelain", "--", "lib", "experiments", "bin")),
    }


def _now() -> str:
    return _dt.datetime.now().isoformat(timespec="seconds")


class Run:
    """One recorded run of an experiment. Writes run.json at start, on every record, at finish."""

    def __init__(self, exp_id: str, label: str = "", *, params: dict | None = None,
                 protocol: dict | None = None, data=None, note: str = ""):
        self.exp_dir = find_experiment(exp_id)
        self.exp_id = self.exp_dir.name.split("-")[0]
        stamp = _dt.datetime.now().strftime("%Y%m%d-%H%M%S")
        run_id = f"{stamp}-{re.sub(r'[^A-Za-z0-9_.-]+', '-', label)}" if label else stamp
        base, n = run_id, 2
        while (self.exp_dir / "runs" / run_id).exists():
            run_id, n = f"{base}-{n}", n + 1
        self.run_id = run_id
        self.dir = self.exp_dir / "runs" / run_id
        self.dir.mkdir(parents=True)
        self.scratch = scratch_root() / self.exp_id / run_id      # one scratch dir per run:
        self.scratch.mkdir(parents=True, exist_ok=True)           # never mix fits
        self.artifacts = artifacts_root() / self.exp_id / run_id  # retained outputs (not in git)
        self._t0 = time.time()
        self.record = {
            "experiment": self.exp_dir.name, "run_id": run_id, "label": label,
            "status": "running", "started": _now(), "finished": None, "duration_s": None,
            "params": dict(params or {}), "protocol": protocol or {},
            "protocol_fingerprint": protocol_fingerprint(protocol),
            "data": data_fingerprint(data) if data else None,
            "metrics": {}, "metrics_unavailable": [], "selection": None,
            "paths": {"scratch": str(self.scratch), "artifacts": str(self.artifacts)},
            "evidence": [], "notes": [note] if note else [], "error": None,
            "env": capture_env(),
        }
        self._write()

    # -- recording -----------------------------------------------------------------------
    def log_params(self, **params):
        self.record["params"].update(params)
        self._write()

    def note(self, text: str):
        self.record["notes"].append(text)
        self._write()

    def record_metrics(self, metrics: dict, prefix: str = ""):
        """Add metrics you computed yourself (a baseline, a custom split). Use 'val.'/'test.' prefixes."""
        flat = flatten_metrics(metrics, f"{prefix}." if prefix else "")
        for k, v in flat.items():
            if v is None:
                self.record["metrics_unavailable"].append(k)
            else:
                self.record["metrics"][k] = v
        self._write()

    def record_training(self, result, plan=None):
        """Store a TrainingResult: .metrics, .bundle_dir, the resolved plan, and trial evidence."""
        self.record_metrics(getattr(result, "metrics", None) or {})
        bundle = getattr(result, "bundle_dir", None)
        if bundle:
            run_dir = Path(bundle).parent.resolve()  # fresh fit only (kumo-training-diagnostics)
            self.record["paths"].update(bundle_dir=str(bundle), kumo_run_dir=str(run_dir))
            self._collect_evidence(run_dir)
        if plan is not None and hasattr(plan, "as_json"):
            resolved = plan.as_json()
            if isinstance(resolved, str):
                try:
                    resolved = json.loads(resolved)
                except ValueError:
                    pass
            (self.dir / "plan.json").write_text(tidy_home(json.dumps(resolved, indent=2, default=str)))
            self.record["paths"]["plan"] = "plan.json"
        self._write()

    def _collect_evidence(self, run_dir: Path):
        if not run_dir.is_dir():
            self.note(f"kumo run dir missing at record time: {run_dir}")
            return
        for src in sorted(run_dir.rglob("*")):
            if src.name not in EVIDENCE_NAMES or not src.is_file():
                continue
            if src.stat().st_size > EVIDENCE_MAX_BYTES:
                self.note(f"evidence skipped (>{EVIDENCE_MAX_BYTES} bytes): {src}")
                continue
            dst = self.dir / "evidence" / src.relative_to(run_dir)
            dst.parent.mkdir(parents=True, exist_ok=True)
            try:                                   # text evidence: home folder as ~, like run.json
                dst.write_text(tidy_home(src.read_text()))
                shutil.copystat(src, dst)
            except UnicodeDecodeError:
                shutil.copy2(src, dst)
            self.record["evidence"].append(str(dst.relative_to(self.dir)))
            if src.name == "best_trainer.json":
                try:
                    self.record["selection"] = json.loads(src.read_text())
                except ValueError:
                    self.note(f"unreadable best_trainer.json: {src}")

    # -- lifecycle -----------------------------------------------------------------------
    def finish(self, status: str = "ok", error: str | None = None):
        self.record.update(status=status, finished=_now(),
                           duration_s=round(time.time() - self._t0, 1), error=error)
        self._write()
        return self.dir

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        if exc_type is None:
            self.finish("ok")
        else:
            status = "interrupted" if exc_type is KeyboardInterrupt else "failed"
            self.finish(status, "".join(traceback.format_exception(exc_type, exc, tb))[-8000:])
        return False  # never swallow the exception

    def _write(self):
        tmp = self.dir / "run.json.tmp"
        tmp.write_text(tidy_home(json.dumps(self.record, indent=2, default=str)))
        tmp.replace(self.dir / "run.json")


def load_runs(exp_dir: Path) -> list[dict]:
    runs = []
    for f in sorted(exp_dir.glob("runs/*/run.json")):
        try:
            r = json.loads(f.read_text())
        except ValueError:
            r = {"run_id": f.parent.name, "status": "unreadable", "metrics": {}}
        r["_dir"] = str(f.parent)
        runs.append(r)
    return runs


HIGHER = ("auroc", "auprc", "auc", "ap", "average_precision", "precision", "recall", "f1",
          "accuracy", "acc", "map", "ndcg", "hit", "mrr", "r2", "coverage")
LOWER = ("rmse", "mae", "mse", "mape", "smape", "loss", "error", "brier", "logloss")


def direction(metric: str) -> str | None:
    """'max', 'min' or None (unknown: never guess a winner)."""
    leaf = re.split(r"[./]", metric.lower())[-1]
    tokens = set(re.split(r"[^a-z0-9]+", leaf))
    if tokens & set(LOWER) or any(leaf.endswith(t) for t in LOWER):
        return "min"
    if tokens & set(HIGHER) or any(leaf.startswith(t) for t in HIGHER):
        return "max"
    return None


def is_test_metric(metric: str) -> bool:
    return bool(re.search(r"(^|[._/])(test|holdout)([._/]|$)", metric.lower()))
