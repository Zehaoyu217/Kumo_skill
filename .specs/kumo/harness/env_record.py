"""Order of work, step 2: record the environment. Appends one JSON line to kb/results/env.jsonl.

python env_record.py [--no-weights]

Records package versions, Python, OS, cores, RAM, CUDA/MPS, whether the explain-LLM key is set
(it must not be), whether a NIM URL is configured, and whether real weights load:
sdm.models.KumoTabular(task="regression", size="small") with the default pretrained=True.
"""
from __future__ import annotations

import datetime as dt
import importlib.metadata as md
import json
import os
import platform
import subprocess
import sys
import time
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "kb" / "results" / "env.jsonl"
PACKAGES = ["structured-data-models", "kumo-relational-client", "kumo-relational-engine",
            "kumo-connectors", "torch", "numpy", "pandas", "pyarrow", "scikit-learn",
            "statsmodels", "antlr4-python3-runtime", "duckdb", "huggingface-hub", "safetensors", "pyg-lib"]
NIM_VARS = ["KUMO_RELATIONAL_URL", "KUMO_NIM_URL", "NIM_URL", "KUMO_URL"]


def ram_gb():
    try:
        if sys.platform == "darwin":
            return int(subprocess.run(["sysctl", "-n", "hw.memsize"], capture_output=True,
                                      text=True).stdout) / 2**30
        return os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 2**30
    except Exception:
        return None


def versions():
    out = {}
    for p in PACKAGES:
        try:
            out[p] = md.version(p)
        except md.PackageNotFoundError:
            out[p] = None
    return out


def weights_check():
    t0 = time.time()
    try:
        import sdm
        model = sdm.models.KumoTabular(task="regression", size="small")
        n = sum(p.numel() for p in model.parameters()) if hasattr(model, "parameters") else None
        return {"loaded": True, "seconds": round(time.time() - t0, 1), "parameters": n,
                "hf_offline": os.environ.get("HF_HUB_OFFLINE")}
    except Exception as error:
        return {"loaded": False, "seconds": round(time.time() - t0, 1),
                "error": f"{type(error).__name__}: {error}"[:2000],
                "trace_tail": traceback.format_exc()[-1500:]}


def main():
    import torch
    rec = {
        "recorded": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "python": platform.python_version(), "implementation": platform.python_implementation(),
        "os": platform.platform(), "machine": platform.machine(),
        "cores": os.cpu_count(), "ram_gb": round(ram_gb() or 0, 1),
        "cuda_available": torch.cuda.is_available(),
        "mps_available": bool(getattr(torch.backends, "mps", None) and torch.backends.mps.is_available()),
        "torch_threads_default": torch.get_num_threads(),
        "packages": versions(),
        "explain_llm_key_set": bool(os.environ.get("KUMO_RELATIONAL_EXPLAIN_LLM_API_KEY")),
        "nim_url": next((os.environ[v] for v in NIM_VARS if os.environ.get(v)), None),
        "weights": None if "--no-weights" in sys.argv else weights_check(),
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("a") as f:
        f.write(json.dumps(rec) + "\n")
    print(json.dumps(rec, indent=2))


if __name__ == "__main__":
    main()
