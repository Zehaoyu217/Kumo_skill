"""Probe for K1-17 r2: does encoding context and query separately change predictions when the query
holds only a subset of the categories (lines L06..L11), or an unseen category?

python one_frame_probe.py  -> prints max |q500 one-frame - q500 two-frame| per case
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import torch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import generators as G  # noqa: E402

torch.set_num_threads(4)
import sdm  # noqa: E402

OV = {"line": "categorical", "qtr": "categorical"}
hist, _ = G.make_macro_panel(n_lines=12, n_q=100, seed=0)
ctx, qry, _ = G.split_panel(hist, n_test_q=16)
m = sdm.models.KumoTabular(task="regression", size="small")


def one(c, q):
    both = pd.concat([c[G.FEATS + ["y"]], q[G.FEATS].assign(y=np.nan)], ignore_index=True)
    t = sdm.TableTensor.from_pandas(df=both, stypes=sdm.infer_stypes(both, overrides=OV))
    n = len(c)
    return t[:n].drop_columns("y"), t[:n, "y"], t[n:].drop_columns("y")


def two(c, q):
    tc = sdm.TableTensor.from_pandas(df=c[G.FEATS + ["y"]], stypes=sdm.infer_stypes(c[G.FEATS + ["y"]], overrides=OV))
    tq = sdm.TableTensor.from_pandas(df=q[G.FEATS], stypes=sdm.infer_stypes(q[G.FEATS], overrides=OV))
    return tc.drop_columns("y"), tc[:, "y"], tq


def pred(x):
    with torch.no_grad():
        return m(x_context=x[0], y_context=x[1], x_query=x[2], num_estimators=2,
                 generator=torch.Generator().manual_seed(0)).to_arrow().to_pandas()["q500"].to_numpy()


cases = {"all lines": qry, "subset L06-L11": qry[qry["line"] >= "L06"].reset_index(drop=True),
         "one line L07": qry[qry["line"] == "L07"].reset_index(drop=True),
         "unseen line": qry[qry["line"] == "L07"].assign(line="L99").reset_index(drop=True)}
for name, q in cases.items():
    try:
        a, b = pred(one(ctx, q)), pred(two(ctx, q))
        rm = lambda p: float(np.sqrt(np.mean((p - q["y"].to_numpy()) ** 2)))
        print(f"{name:16s} rows={len(q):3d} max|diff|={np.max(np.abs(a - b)):.3g} rmse one={rm(a):.5f} two={rm(b):.5f}")
    except Exception as e:
        print(f"{name:16s} ERROR {type(e).__name__}: {str(e)[:200]}")
