"""Kumo Tabular wrappers that run the guards. Import with the skill's tools/ folder on sys.path:

    import sys; sys.path.insert(0, "<skill>/tools")
    import tabular as T
    xc, yc, xq = T.tables(ctx, qry, feats, "y", overrides={"line": "categorical"}, device="mps")
    q = T.regress(xc, yc, xq, seed=0, device="mps")                              # 999 quantiles
    p = T.classify(xc, yc, xq, seed=0, device="mps")                             # Probabilities
    p["1"]                                                                       # by label only
    T.report({"auroc": 0.76}, baseline={"auroc": 0.75}, rows_sha=a, baseline_rows_sha=a)

Every wrapper takes allow=[...] or allow={guard: reason} to override a guard; overrides are logged.
"""
from __future__ import annotations

import hashlib
import re

import numpy as np
import pandas as pd

import guards as G

_SIGN_CHECKS: set[str] = set()


def _sdm():
    import sdm
    return sdm


def _torch():
    import torch
    return torch


def frame_sha(df: pd.DataFrame) -> str:
    return hashlib.sha256(df.to_csv(index=False).encode()).hexdigest()[:16]


def tables(ctx: pd.DataFrame, qry: pd.DataFrame, feats: list[str], target: str, overrides: dict | None = None,
           device: str = "cpu"):
    """Encode context and query in one frame, then slice. On device="mps" float64 columns are cast to
    float32 first: MPS has no float64 and from_pandas fails on a float64 categorical column."""
    sdm = _sdm()
    if pd.api.types.is_bool_dtype(ctx[target]):        # bool next to the query's NaN would become object
        ctx = ctx.assign(**{target: ctx[target].astype(int)})
        overrides = {**(overrides or {}), target: "categorical"}
    both = pd.concat([ctx[feats + [target]], qry[feats].assign(**{target: np.nan})], ignore_index=True)
    if overrides and overrides.get(target) == "categorical" and pd.api.types.is_numeric_dtype(both[target]):
        both[target] = both[target].astype("Int64")      # integer labels "0", "1", never "0.0", "1.0"
    if str(device).startswith("mps"):
        f64 = both.select_dtypes("float64").columns
        both = both.astype({c: "float32" for c in f64})
    t = sdm.TableTensor.from_pandas(df=both, stypes=sdm.infer_stypes(both, overrides=overrides or {}),
                                    device=device)
    n = len(ctx)
    return t[:n].drop_columns(target), t[:n, target], t[n:].drop_columns(target)


def _generator(seed, device="cpu"):
    return None if seed is None else _torch().Generator(device=device).manual_seed(int(seed))


def _on(device, *tensors):
    """Move inputs to the model's device. A CPU table with float64 categories cannot move to MPS:
    build it with tables(..., device="mps") instead, which casts floats to float32."""
    try:
        return [t.to(device) if hasattr(t, "to") else t for t in tensors]
    except TypeError as error:
        raise TypeError(f"{error} Build the tables with tables(..., device={device!r}), which casts "
                        "float64 columns to float32 for MPS.") from error


def regress(xc, yc, xq, *, size="large", num_estimators=1, seed=0, y_reference=None, allow=None,
            device="cpu") -> pd.DataFrame:
    """999 quantiles q001..q999. Pass y_reference (backtest targets or latest observed values)
    to run the level_target guard."""
    if y_reference is not None:
        y_ctx = yc.to_arrow().to_pandas().iloc[:, 0].to_numpy() if hasattr(yc, "to_arrow") else yc
        G.enforce(G.level_target(y_ctx, y_reference), allow)
    m = _sdm().models.KumoTabular(task="regression", size=size, device=device)
    xc, yc, xq = _on(device, xc, yc, xq)
    with _torch().no_grad():
        out = m(x_context=xc, y_context=yc, x_query=xq, num_estimators=num_estimators,
                generator=_generator(seed, device))
    return out.to_arrow().to_pandas()


class Probabilities:
    """Class probabilities that can only be read by label."""

    def __init__(self, frame: pd.DataFrame, allow=None):
        whole = {c: str(c)[:-2] for c in frame.columns if re.fullmatch(r"-?\d+\.0", str(c))}
        self.frame, self._allow = frame.rename(columns=whole), allow       # "1.0" (a float target) reads as "1"
        self.labels = [str(c) for c in frame.columns]

    def __getitem__(self, key):
        G.enforce(G.prob_by_label(key, self.frame.columns), self._allow)
        return self.frame[str(key)].to_numpy()

    def to_pandas(self):
        """Columns sorted by label, so a positional read of the copy is at least stable."""
        return self.frame[sorted(self.frame.columns, key=str)]


def classify(xc, yc, xq, *, size="large", num_estimators=1, seed=0, allow=None, device="cpu") -> Probabilities:
    G.enforce(G.seeded(seed, "classification"), allow)
    m = _sdm().models.KumoTabular(task="classification", size=size, device=device)
    xc, yc, xq = _on(device, xc, yc, xq)
    with _torch().no_grad():
        out = m(x_context=xc, y_context=yc, x_query=xq, num_estimators=num_estimators,
                generator=_generator(seed, device))
    return Probabilities(out.to_arrow().to_pandas(), allow)


def check_features(features: dict, tables_meta: dict, allow_columns: dict | None = None, allow=None):
    """Leak guard for a feature frame: features maps column -> source table."""
    return G.enforce(G.undated_table_columns(features, tables_meta, allow_columns), allow)


def sign_check(ctx: pd.DataFrame, qry: pd.DataFrame, feats: list[str], target: str, driver: str,
               shock: float, expected_sign: int, *, overrides=None, min_share=0.9, group=None, **kw) -> dict:
    """Shock one driver whose true direction is known; pass if the mean response has that sign in at
    least min_share of groups (or overall). Registers the context as sign-checked for scenario()."""
    base = qry.copy()
    up = qry.copy()
    up[driver] = up[driver] + shock
    stacked = pd.concat([base, up], ignore_index=True)
    xc, yc, xq = tables(ctx, stacked, feats, target, overrides, device=kw.get("device", "cpu"))
    q = regress(xc, yc, xq, **kw)["q500"].to_numpy()
    delta = q[len(base):] - q[:len(base)]
    if group:
        means = pd.Series(delta).groupby(base[group].to_numpy()).mean()
        share = float((np.sign(means) == expected_sign).mean())
    else:
        share = float(np.sign(delta.mean()) == expected_sign)
    ok = share >= min_share
    if ok:
        _SIGN_CHECKS.add(frame_sha(ctx[feats + [target]]))
    return {"ok": ok, "share": share, "mean_delta": float(delta.mean()), "driver": driver, "shock": shock}


def scenario(ctx: pd.DataFrame, scenarios: dict[str, pd.DataFrame], feats, target, *, overrides=None,
             allow=None, **kw) -> dict[str, pd.DataFrame]:
    """Predict each scenario's query rows from one shared encoding. Requires a passing sign_check
    on the same context first (scenario_sign guard)."""
    G.enforce(G.scenario_sign(frame_sha(ctx[feats + [target]]), _SIGN_CHECKS), allow)
    names = list(scenarios)
    stacked = pd.concat([scenarios[n] for n in names], ignore_index=True)
    xc, yc, xq = tables(ctx, stacked, feats, target, overrides, device=kw.get("device", "cpu"))
    q = regress(xc, yc, xq, **kw)
    out, i = {}, 0
    for n in names:
        k = len(scenarios[n])
        out[n] = q.iloc[i:i + k].reset_index(drop=True)
        i += k
    return out


def report(score: dict, baseline: dict | None, rows_sha: str | None = None,
           baseline_rows_sha: str | None = None, allow=None) -> dict:
    """The only way to print a score: next to its baseline on the same rows."""
    G.enforce(G.baseline_present(score, baseline, rows_sha, baseline_rows_sha), allow)
    return {"kumo": score, "baseline": baseline, "rows_sha": rows_sha}
