"""Does Kumo Tabular run on Apple MPS, and does it agree with CPU? One K1-01 cell, large, 8 estimators.

python mps_probe.py   -> appends to ../kb/results/phase0/mps_probe.jsonl
"""
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import torch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import generators as G  # noqa: E402

torch.set_num_threads(4)
import sdm  # noqa: E402

hist, truth = G.make_macro_panel(n_lines=12, n_q=100, seed=0)
ctx, qry, _ = G.split_panel(hist, n_test_q=16)
both = pd.concat([ctx[G.FEATS + ["y"]], qry[G.FEATS].assign(y=np.nan)], ignore_index=True)
rec = {}
outs = {}
for dev in ("cpu", "mps"):
    try:
        t = sdm.TableTensor.from_pandas(df=both, stypes=sdm.infer_stypes(both, overrides={"line": "categorical",
                                        "qtr": "categorical"}), device=dev)
        n = len(ctx)
        m = sdm.models.KumoTabular(task="regression", size="large", device=dev)
        t0 = time.time()
        with torch.no_grad():
            out = m(x_context=t[:n].drop_columns("y"), y_context=t[:n, "y"], x_query=t[n:].drop_columns("y"),
                    num_estimators=8, generator=torch.Generator(device=dev).manual_seed(0))
        q = out.to_arrow().to_pandas()["q500"].to_numpy()
        outs[dev] = q
        rec[dev] = {"seconds": round(time.time() - t0, 2),
                    "rmse_y": float(np.sqrt(np.mean((q - qry["y"].to_numpy()) ** 2)))}
    except Exception as e:
        rec[dev] = {"error": f"{type(e).__name__}: {str(e)[:300]}"}
if len(outs) == 2:
    rec["max_abs_diff_q500"] = float(np.max(np.abs(outs["cpu"] - outs["mps"])))
out = Path(__file__).resolve().parent.parent / "kb" / "results" / "phase0" / "mps_probe.jsonl"
with out.open("a") as f:
    f.write(json.dumps(rec) + "\n")
print(json.dumps(rec))
