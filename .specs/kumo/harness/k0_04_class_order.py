"""K0-04: class probability column order, unseeded and seeded.

Runs a small KumoTabular classification several times on the same data: N_UNSEEDED times with no
generator, N_SEEDED times with generator=torch.Generator().manual_seed(7), and prints the column
order of each output. Expected [run-rw]: unseeded order varies between ['0','1'] and ['1','0'];
seeded order is constant. Appends a JSON record to ../kb/results/phase0/k0_04.jsonl.

python k0_04_class_order.py [--real] [--unseeded N] [--seeded N]
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import torch

torch.set_num_threads(int(os.environ.get("KUMO_THREADS", "1")))
import sdm  # noqa: E402

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "kb" / "results" / "phase0" / "k0_04.jsonl"

ap = argparse.ArgumentParser()
ap.add_argument("--real", action="store_true", help="pretrained weights instead of random")
ap.add_argument("--unseeded", type=int, default=4)
ap.add_argument("--seeded", type=int, default=3)
a = ap.parse_args()

rng = np.random.default_rng(0)
X = rng.normal(size=(1200, 6))
df = pd.DataFrame(X, columns=[f"x{i}" for i in range(6)])
df["y"] = (X[:, 0] + rng.normal(size=len(df)) > 0.8).astype(int)
table = sdm.TableTensor.from_pandas(df=df, stypes=sdm.infer_stypes(df, overrides={"y": "categorical"}),
                                    device="cpu")
n = 1000
xc, yc, xq = table[:n].drop_columns("y"), table[:n, "y"], table[n:].drop_columns("y")


def order(generator):
    model = sdm.models.KumoTabular(task="classification", size="small", pretrained=a.real, device="cpu")
    with torch.no_grad():
        out = model(x_context=xc, y_context=yc, x_query=xq, num_estimators=1, generator=generator)
    return list(out.to_arrow().to_pandas().columns)


unseeded = [order(None) for _ in range(a.unseeded)]
seeded = [order(torch.Generator().manual_seed(7)) for _ in range(a.seeded)]
rec = {"experiment": "K0-04", "recorded": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
       "sdm": sdm.__version__, "torch": torch.__version__, "python": sys.version.split()[0],
       "weights": "pretrained" if a.real else "random", "unseeded": unseeded, "seeded": seeded,
       "unseeded_orders_distinct": len({tuple(o) for o in unseeded}),
       "seeded_orders_distinct": len({tuple(o) for o in seeded})}
OUT.parent.mkdir(parents=True, exist_ok=True)
with OUT.open("a") as f:
    f.write(json.dumps(rec) + "\n")
print(json.dumps(rec, indent=1))
