"""Helpers shared by the experiment modules. Every Kumo call that an experiment makes goes
through here, so the traps the brief found are handled once:
  - context and query are encoded from ONE frame, then sliced (api-one-frame)
  - classification always passes a seeded generator and selects the class by label (api-class-order)
"""
from __future__ import annotations

import os
import resource
import sys
import time
import warnings
from contextlib import contextmanager

import numpy as np
import pandas as pd
import torch

torch.set_num_threads(int(os.environ.get("KUMO_THREADS", "4")))
import sdm  # noqa: E402

DEVICE = os.environ.get("KUMO_DEVICE") or ("cuda" if torch.cuda.is_available() else "cpu")
_MODEL_CACHE: dict = {}


def threads() -> int:
    return torch.get_num_threads()


def peak_rss_gb() -> float:
    div = 1e9 if sys.platform == "darwin" else 1e6
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / div


@contextmanager
def timed(metrics: dict, key: str = "seconds"):
    t0 = time.time()
    yield
    metrics[key] = round(time.time() - t0, 3)


@contextmanager
def caught(warn_list: list):
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        yield
    seen = set()
    for x in w:
        msg = f"{x.category.__name__}: {str(x.message)[:200]}"
        if msg not in seen and "unauthenticated" not in msg.lower():
            seen.add(msg)
            warn_list.append(msg)


def model(cls_name: str, **kw):
    """Cached model instances: weights load once per process."""
    key = (cls_name, tuple(sorted(kw.items())))
    if key not in _MODEL_CACHE:
        _MODEL_CACHE[key] = getattr(sdm.models, cls_name)(device=DEVICE, **kw)
    return _MODEL_CACHE[key]


def gen(seed: int):
    return torch.Generator(device=DEVICE).manual_seed(int(seed))


def for_device(df: pd.DataFrame) -> pd.DataFrame:
    """MPS has no float64: TableTensor.from_pandas(device='mps') raises on a categorical column with
    float64 values (ops-mps-float64). Cast float64 columns to float32 on MPS; leave CPU untouched."""
    if not DEVICE.startswith("mps"):
        return df
    cols = df.select_dtypes("float64").columns
    return df.astype({c: "float32" for c in cols}) if len(cols) else df


# ---------------------------------------------------------------- tabular
def tables_one_frame(ctx: pd.DataFrame, qry: pd.DataFrame, feats: list[str], target: str,
                     overrides: dict | None = None):
    """Encode context + query together, then slice: shared category encodings."""
    both = pd.concat([ctx[feats + [target]], qry[feats].assign(**{target: np.nan})], ignore_index=True)
    if overrides and overrides.get(target) == "categorical":
        both[target] = both[target].astype("Int64")
    both = for_device(both)
    table = sdm.TableTensor.from_pandas(df=both, stypes=sdm.infer_stypes(both, overrides=overrides or {}),
                                        device=DEVICE)
    n = len(ctx)
    return table[:n].drop_columns(target), table[:n, target], table[n:].drop_columns(target)


def tables_two_frames(ctx, qry, feats, target, overrides=None):
    """The trap: context and query encoded separately (K1-17)."""
    c, q = for_device(ctx[feats + [target]]), for_device(qry[feats])
    tc = sdm.TableTensor.from_pandas(df=c, stypes=sdm.infer_stypes(c, overrides=overrides or {}), device=DEVICE)
    tq = sdm.TableTensor.from_pandas(df=q, stypes=sdm.infer_stypes(q, overrides={
        k: v for k, v in (overrides or {}).items() if k in feats}), device=DEVICE)
    return tc.drop_columns(target), tc[:, target], tq


def regress(xc, yc, xq, *, size="large", num_estimators=8, seed=0) -> pd.DataFrame:
    m = model("KumoTabular", task="regression", size=size)
    with torch.no_grad():
        out = m(x_context=xc, y_context=yc, x_query=xq, num_estimators=num_estimators, generator=gen(seed))
    return out.to_arrow().to_pandas()


def classify(xc, yc, xq, *, size="large", num_estimators=8, seed=0, positive="1") -> np.ndarray:
    m = model("KumoTabular", task="classification", size=size)
    with torch.no_grad():
        out = m(x_context=xc, y_context=yc, x_query=xq, num_estimators=num_estimators, generator=gen(seed))
    df = out.to_arrow().to_pandas()
    return df[str(positive)].to_numpy()          # by label, never by position


def rmse(a, b) -> float:
    return float(np.sqrt(np.mean((np.asarray(a, float) - np.asarray(b, float)) ** 2)))


def quantile_cols(df: pd.DataFrame) -> list[str]:
    return [c for c in df.columns if c.startswith("q") and c[1:].isdigit()]


def pit(df: pd.DataFrame, y) -> np.ndarray:
    """Probability integral transform from the 999 quantile columns."""
    cols = quantile_cols(df)
    q = df[cols].to_numpy()
    return (q < np.asarray(y, float)[:, None]).mean(axis=1)
