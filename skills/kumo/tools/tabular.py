"""Kumo Tabular wrappers that run the guards. Import with the skill's tools/ folder on sys.path:

    import sys; sys.path.insert(0, "<skill>/tools")
    import tabular as T
    fit = T.fit(ctx, feats, "y", task="regression", device="mps")               # a fitted model (fitted.Fit)
    q = fit.predict(qry)                                                         # 999 quantiles
    xc, yc, xq = T.tables(ctx, qry, feats, "y", overrides={"line": "categorical"}, device="mps")
    q = T.regress(xc, yc, xq, seed=0, device="mps")                              # 999 quantiles
    p = T.classify(xc, yc, xq, seed=0, device="mps")                             # Probabilities
    p["1"]                                                                       # by label only
    T.context_attention(fit, qry.iloc[:1])          # the context rows one prediction looked at most
    T.context_influence(fit, qry.iloc[:1], "line")  # how much leaving each line out moves it
    T.report({"auroc": 0.76}, baseline={"auroc": 0.75}, rows_sha=a, baseline_rows_sha=a)

Every wrapper takes allow=[...] or allow={guard: reason} to override a guard; overrides are logged.
Every call leaves its fitted model in fitted.LAST for tools/report.py.
"""
from __future__ import annotations

import hashlib
import re
import time

import numpy as np
import pandas as pd

import fitted as FT
import guards as G

_SIGN_CHECKS: set[str] = set()
_WEIGHTS: dict = {}          # one loaded network per (task, size, device); each Fit keeps its own cache


def _sdm():
    import sdm
    return sdm


def _torch():
    import torch
    return torch


def frame_sha(df: pd.DataFrame) -> str:
    """The row fingerprint used by report() and the scenario guard (same as fitted.frame_sha)."""
    return FT.frame_sha(df)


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


def _model(task: str, size: str, device):
    key = (task, size, str(device))
    if key not in _WEIGHTS:                                      # load the weights once per process
        _WEIGHTS[key] = _sdm().models.KumoTabular(task=task, size=size, device=device)
    return _WEIGHTS[key]


def free():
    """Drop the loaded networks (fits made before keep their caches but cannot predict)."""
    _WEIGHTS.clear()


def _stypes_of(schema) -> dict:
    return {c: s for s, cols in schema.columns.items() for c in cols}


def _encode(df: pd.DataFrame, stypes: dict, device):
    if str(device).startswith("mps"):
        f64 = df.select_dtypes("float64").columns
        df = df.astype({c: "float32" for c in f64})
    return _sdm().TableTensor.from_pandas(df=df, stypes={c: stypes[c] for c in df.columns}, device=device)


def _fit_tensors(task, xc, yc, *, size, num_estimators, seed, device):
    m = _model(task, size, device)
    t0 = time.perf_counter()
    m.fit(xc, yc, num_estimators=num_estimators, generator=_generator(seed, device))
    return m, m._cache, time.perf_counter() - t0


def _predict_cache(f: FT.Fit, xq, allow=None, rows=None):
    if f.cache is None:
        raise RuntimeError("this Fit was released; call fit.refit(context) for a new one")
    if rows is not None and f.context is not None:
        f.guards.append(G.enforce(G.feature_range(f.context[f.features], rows, f.features), allow))
        del f.guards[:-50]
    m = f.model
    m._cache = f.cache                                           # this Fit's context on the shared network
    t0 = time.perf_counter()
    out = m.predict(xq).to_arrow().to_pandas()
    f.seconds["predict"] = round(time.perf_counter() - t0, 3)
    return out if f.task == "regression" else Probabilities(out, allow)


def fit(ctx: pd.DataFrame, feats: list[str], target: str, *, task: str, overrides: dict | None = None,
        size="large", num_estimators=1, seed=0, device="cpu", y_reference=None, allow=None) -> FT.Fit:
    """Fit Kumo Tabular on the context rows and keep the fitted model: fit.predict(rows) scores new
    rows on the same context, and tools/report.py reads the Fit. task is "regression" or
    "classification" (the target is then categorical)."""
    if task not in ("regression", "classification"):
        raise ValueError(f"task must be 'regression' or 'classification', got {task!r}")
    start = len(G.RECENT)
    sdm = _sdm()
    data = ctx[list(feats) + [target]].reset_index(drop=True).copy()
    over = dict(overrides or {})
    if task == "classification":
        G.enforce(G.seeded(seed, "classification"), allow)
        if pd.api.types.is_bool_dtype(data[target]):
            data[target] = data[target].astype(int)
        if pd.api.types.is_numeric_dtype(data[target]):
            data[target] = data[target].astype("Int64")          # labels "0", "1", never "0.0", "1.0"
        over[target] = "categorical"
    else:
        G.enforce(G.seeded(seed, "regression"), allow)
        if y_reference is not None:
            G.enforce(G.level_target(data[target].to_numpy(float), y_reference), allow)
    enc = data
    if str(device).startswith("mps"):
        enc = data.astype({c: "float32" for c in data.select_dtypes("float64").columns})
    stypes = sdm.infer_stypes(enc, overrides=over)
    t = sdm.TableTensor.from_pandas(df=enc, stypes=stypes, device=device)
    n = len(enc)
    xc, yc = t[:n].drop_columns(target), t[:n, target]
    m, cache, secs = _fit_tensors(task, xc, yc, size=size, num_estimators=num_estimators, seed=seed,
                                  device=device)
    f = FT.Fit(family="tabular", task=task, model=m, model_name="KumoTabular",
               settings=dict(size=size, num_estimators=num_estimators, seed=seed, device=str(device)),
               context=data, target=target, features=list(feats),
               stypes={c: str(s) for c, s in stypes.items()}, cache=cache,
               guards=list(G.RECENT[start:]), seconds={"fit": round(secs, 3)},
               extra={"overrides": {k: str(v) for k, v in (overrides or {}).items()}})
    feat_st = {c: stypes[c] for c in feats}
    f._predict = lambda rows, **kw: _predict_cache(f, _encode(rows[list(feats)].reset_index(drop=True),
                                                              feat_st, device), kw.get("allow", allow),
                                                   rows=None if kw.get("check") is False else rows)
    f._refit = lambda rows, **kw: fit(rows, feats, target, task=task, overrides=overrides, size=size,
                                      num_estimators=kw.get("num_estimators", num_estimators),
                                      seed=kw.get("seed", seed), device=device, allow=allow)
    f.call = {"module": "tabular", "fn": "fit", "args": [data, list(feats), target],
              "kwargs": dict(task=task, overrides=overrides, size=size, num_estimators=num_estimators, seed=seed,
                             device=str(device), allow=allow)}
    return FT.keep(f)


def _tensor_fit(task, m, cache, secs, xc, yc, xq, out, settings, start, allow=None) -> FT.Fit:
    """The Fit left by regress()/classify(), which take encoded tensors."""
    st = _stypes_of(xc.schema) if hasattr(xc, "schema") else {}
    ctx = FT.as_frame(xc)
    ycol = FT.as_frame(yc)
    target = str(ycol.columns[0]) if ycol is not None and len(ycol.columns) else "y"
    if ycol is not None:
        ctx = ctx.assign(**{target: ycol.iloc[:, 0].to_numpy()})
    f = FT.Fit(family="tabular", task=task, model=m, model_name="KumoTabular", settings=settings,
               context=ctx, target=target, features=[c for c in ctx.columns if c != target],
               stypes={c: str(s) for c, s in st.items()}, query=FT.as_frame(xq), output=out, cache=cache,
               guards=list(G.RECENT[start:]), seconds={"fit": round(secs, 3)})
    if st:
        device = settings["device"]
        f._predict = lambda rows, **kw: _predict_cache(f, _encode(rows[f.features].reset_index(drop=True),
                                                                  st, device), kw.get("allow", allow),
                                                       rows=None if kw.get("check") is False else rows)
        over = {c: str(s) for c, s in st.items()}                 # the same encoding when refit from frames
        kwargs = dict(task=task, overrides=over, size=settings["size"], num_estimators=settings["num_estimators"],
                      seed=settings["seed"], device=device, allow=allow)
        f._refit = lambda rows, **kw: fit(rows, f.features, target, **{**kwargs, **{k: v for k, v in kw.items()
                                                                                    if k in ("seed", "num_estimators")}})
        f.call = {"module": "tabular", "fn": "fit", "args": [ctx, list(f.features), target], "kwargs": kwargs}
    return FT.keep(f)


def regress(xc, yc, xq, *, size="large", num_estimators=1, seed=0, y_reference=None, allow=None,
            device="cpu") -> pd.DataFrame:
    """999 quantiles q001..q999. Pass y_reference (backtest targets or latest observed values)
    to run the level_target guard."""
    start = len(G.RECENT)
    G.enforce(G.seeded(seed, "regression"), allow)
    if y_reference is not None:
        y_ctx = yc.to_arrow().to_pandas().iloc[:, 0].to_numpy() if hasattr(yc, "to_arrow") else yc
        G.enforce(G.level_target(y_ctx, y_reference), allow)
    _range_tensors(xc, xq, allow)
    xc, yc, xq = _on(device, xc, yc, xq)
    m, cache, secs = _fit_tensors("regression", xc, yc, size=size, num_estimators=num_estimators, seed=seed,
                                  device=device)
    out = m.predict(xq).to_arrow().to_pandas()
    _tensor_fit("regression", m, cache, secs, xc, yc, xq, out,
                dict(size=size, num_estimators=num_estimators, seed=seed, device=str(device)), start, allow)
    return out


def _range_tensors(xc, xq, allow):
    if hasattr(xc, "to_arrow") and hasattr(xq, "to_arrow"):
        a, b = FT.as_frame(xc), FT.as_frame(xq)
        num = [c for c in _stypes_of(xc.schema) if str(_stypes_of(xc.schema)[c]).endswith("numerical")]
        G.enforce(G.feature_range(a[num], b[num], num), allow)


class Probabilities:
    """Class probabilities that can only be read by label."""

    def __init__(self, frame: pd.DataFrame, allow=None):
        whole = {c: str(c)[:-2] for c in frame.columns if re.fullmatch(r"-?\d+\.0", str(c))}
        self.frame, self._allow = frame.rename(columns=whole), allow       # "1.0" (a float target) reads as "1"
        self.labels = [str(c) for c in self.frame.columns]

    def __getitem__(self, key):
        G.enforce(G.prob_by_label(key, self.frame.columns), self._allow)
        return self.frame[str(key)].to_numpy()

    def to_pandas(self):
        """Columns sorted by label, so a positional read of the copy is at least stable."""
        return self.frame[sorted(self.frame.columns, key=str)]


def classify(xc, yc, xq, *, size="large", num_estimators=1, seed=0, allow=None, device="cpu") -> Probabilities:
    start = len(G.RECENT)
    G.enforce(G.seeded(seed, "classification"), allow)
    _range_tensors(xc, xq, allow)
    xc, yc, xq = _on(device, xc, yc, xq)
    m, cache, secs = _fit_tensors("classification", xc, yc, size=size, num_estimators=num_estimators,
                                  seed=seed, device=device)
    out = Probabilities(m.predict(xq).to_arrow().to_pandas(), allow)
    _tensor_fit("classification", m, cache, secs, xc, yc, xq, out,
                dict(size=size, num_estimators=num_estimators, seed=seed, device=str(device)), start, allow)
    return out


def check_features(features: dict, tables_meta: dict, allow_columns: dict | None = None, allow=None):
    """Leak guard for a feature frame: features maps column -> source table."""
    return G.enforce(G.undated_table_columns(features, tables_meta, allow_columns), allow)


def placebo_column(ctx: pd.DataFrame, col: str, rng, time=None, group=None) -> np.ndarray:
    """The column with its link to the target cut. Rows without time order: shuffled. With time= (a column of
    ctx, or an array aligned with it): the column's series shifted circularly in time by a random lag of at least
    a tenth of the span, within each group when group= is given, which keeps its autocorrelation. A shuffled
    persistent series looks like noise to the model, so a shuffle band is too narrow for it (K1-31)."""
    v = ctx[col].to_numpy()
    if time is None:
        return rng.permutation(v)
    t = ctx[time].to_numpy() if isinstance(time, str) else np.asarray(time)
    times = np.unique(t)
    n = len(times)
    if group is None and n < len(t) and pd.Series(v).groupby(t).nunique().max() > 1:
        raise ValueError(f"time= with repeated times needs group= (the entity column): {col} differs between "
                         "rows of the same time, so one series cannot be shifted for all of them")
    if n < 8:
        return rng.permutation(v)
    m = max(2, n // 10)
    k = int(rng.integers(m, n - m + 1))
    moved = times[(np.searchsorted(times, t) + k) % n]
    out = v.copy()
    keys = [None] if group is None else list(pd.unique(ctx[group] if isinstance(group, str) else np.asarray(group)))
    gvals = None if group is None else (ctx[group].to_numpy() if isinstance(group, str) else np.asarray(group))
    for g in keys:
        sel = np.ones(len(ctx), bool) if g is None else (gvals == g)
        series = pd.Series(v[sel], index=t[sel])
        series = series[~series.index.duplicated()]
        vals = series.reindex(moved[sel]).to_numpy()
        gap = pd.isna(vals)
        if gap.any():                                     # times this group lacks: its own values, shuffled
            vals[gap] = rng.permutation(v[sel])[gap]
        out[sel] = vals
    return out


def sign_check(ctx: pd.DataFrame, qry: pd.DataFrame, feats: list[str], target: str, driver: str,
               shock: float, expected_sign: int, *, overrides=None, min_share=0.9, group=None, placebo=19,
               alpha=0.05, time=None, **kw) -> dict:
    """Shock one driver whose true direction is known. Passes when the mean response has that sign in at
    least min_share of groups (or overall) AND lies beyond the placebo band: the same shock in `placebo`
    contexts where the driver's link to the target is cut moves the forecast as far in that direction in at
    most a share alpha of them (p = (1 + hits) / (placebo + 1)). The link is cut by shuffling the column, or,
    with time= (a column of ctx), by shifting its series circularly in time (within group= when given): pass
    time= for any driver that moves slowly over time, because a shuffle band is too narrow for it (K1-31).
    Without a band a driver with no effect passes for one of the two signs in every run; placebo=0 skips it
    (the result says so). Cost: placebo + 1 forward passes. Registers (context, driver) for scenario()."""
    if placebo and 1 / (int(placebo) + 1) > alpha:
        raise ValueError(f"placebo={placebo} can never reach p <= {alpha}: use at least {int(np.ceil(1 / alpha)) - 1}")
    base = qry.copy()
    up = qry.copy()
    up[driver] = up[driver] + shock
    G.enforce(G.feature_range(ctx[[driver]], up[[driver]], [driver]), kw.get("allow"))
    stacked = pd.concat([base, up], ignore_index=True)

    def response(c):
        xc, yc, xq = tables(c, stacked, feats, target, overrides, device=kw.get("device", "cpu"))
        q = regress(xc, yc, xq, **kw)["q500"].to_numpy()
        return q[len(base):] - q[:len(base)]

    delta = response(ctx)
    real = FT.LAST                                   # the real fit, not a placebo, stays in fitted.LAST
    if group:
        means = pd.Series(delta).groupby(base[group].to_numpy()).mean()
        share = float((np.sign(means) == expected_sign).mean())
    else:
        share = float(np.sign(delta.mean()) == expected_sign)
    out = {"share": share, "mean_delta": float(delta.mean()), "driver": driver, "shock": shock,
           "expected_sign": int(expected_sign), "ok_without_placebo": bool(share >= min_share)}
    if placebo:
        seed = kw.get("seed", 0)
        rng = np.random.default_rng(10_007 + (0 if seed is None else int(seed)))
        nulls = []
        for _ in range(int(placebo)):
            c = ctx.copy()
            c[driver] = placebo_column(ctx, driver, rng, time=time, group=group if time is not None else None)
            nulls.append(float(response(c).mean()))
        FT.keep(real)
        hits = sum(1 for d in nulls if expected_sign * d >= expected_sign * out["mean_delta"])
        out.update(p_placebo=(1 + hits) / (int(placebo) + 1), placebo_n=int(placebo), placebo_deltas=nulls,
                   placebo_kind="circular time shift" if time is not None else "shuffle",
                   placebo_band=[float(np.quantile(nulls, alpha / 2)), float(np.quantile(nulls, 1 - alpha / 2))],
                   alpha=alpha)
        ok = out["ok_without_placebo"] and out["p_placebo"] <= alpha
    else:
        ok = out["ok_without_placebo"]
        out["note"] = ("no placebo band: a driver with no effect passes this check for one of the two signs "
                       "[claim: tab-sign-naive-null]")
    out["ok"] = bool(ok)
    if ok:
        _SIGN_CHECKS.add(frame_sha(ctx[feats + [target]]))
        _SIGN_CHECKS.add((frame_sha(ctx[feats + [target]]), driver))
    return out


def scenario(ctx: pd.DataFrame, scenarios: dict[str, pd.DataFrame], feats, target, *, overrides=None,
             drivers=None, allow=None, **kw) -> dict[str, pd.DataFrame]:
    """Predict each scenario's query rows from one shared encoding. Requires a passing sign_check on the
    same context first (scenario_sign guard): for each driver named in drivers=[...], or for at least one
    driver when drivers is None. No scenario value may lie more than 1 SD beyond the context's range
    (feature_range guard): the response fades there."""
    sha = frame_sha(ctx[feats + [target]])
    if drivers:
        for d in drivers:
            G.enforce(G.scenario_sign((sha, d), _SIGN_CHECKS), allow)
    else:
        G.enforce(G.scenario_sign(sha, _SIGN_CHECKS), allow)
    names = list(scenarios)
    stacked = pd.concat([scenarios[n] for n in names], ignore_index=True)
    G.enforce(G.feature_range(ctx[feats], stacked[feats], feats), allow)
    xc, yc, xq = tables(ctx, stacked, feats, target, overrides, device=kw.get("device", "cpu"))
    q = regress(xc, yc, xq, allow=allow, **kw)         # the same range rule runs inside: one override covers both
    out, i = {}, 0
    for n in names:
        k = len(scenarios[n])
        out[n] = q.iloc[i:i + k].reset_index(drop=True)
        i += k
    return out


def _recipe_numeric(f: FT.Fit) -> tuple[dict, dict]:
    """{column: FlipSign sign} and {column: Standardize scale} of member 0, for the numerical columns the
    fitted recipe kept (read from the model's cache, as tools/report.py does)."""
    num_in = [c for c in f.features if str(f.stypes.get(c, "")).endswith("numerical")]
    kept, signs, scale = list(num_in), {}, {}
    for name, mod in f.cache["recipe_execution"].recipe._features.named_modules(prefix="features"):
        cls = type(mod).__name__
        if cls == "DropConstantColumns" and ".numerical." in name and mod._kept_indices:
            kept = [num_in[i] for i in mod._kept_indices[0]]
        elif cls == "FlipSign":
            signs = dict(zip(kept, getattr(mod._signs, "0").flatten().tolist()))
        elif (cls == "EnsembleProcessorAdapter" and ".numerical." in name and ".options." not in name
              and type(getattr(mod, "processor", None)).__name__ == "Standardize"):
            scale = dict(zip(kept, mod.processor.scale.flatten().tolist()))
    return {c: signs.get(c, 1.0) for c in kept}, {c: scale.get(c, 1.0) or 1.0 for c in kept}


def gradients(f: FT.Fit, rows: pd.DataFrame, *, quantile: float = 0.5, device=None, discrete: int = 20) -> pd.DataFrame:
    """Signed gradient of one predicted quantile (the median by default) with respect to each raw numerical
    feature, per row, in target units per unit of the feature. sdm's GradientExplainer differentiates with
    respect to the preprocessed inputs (standardized, clipped with a log beyond about 4 SD, sign-flipped per
    column by the recipe's FlipSign, columns shuffled); this maps them back by column name and multiplies by the
    recipe's own derivative for each row and column, measured by a central difference of the preprocessed input
    (sdm's CaptureInputs), so flips, scales and the compression past the range are all undone. That matched
    finite differences of the median on continuous columns (K1-38, K1-40). A numeric column with at most
    `discrete` distinct context values gets NaN: there the query values sit on the column's own values and the
    explainer's slope disagreed in sign with finite differences of the prediction (a count, round 6); use a
    unit step (or sign_check) for it. Regression fits with one estimator only (the explainer's requirement);
    categorical columns get none. frame.attrs["flipped"] lists the columns whose raw explainer sign was
    reversed, frame.attrs["discrete"] the columns left out."""
    if f.family != "tabular" or f.task != "regression":
        raise ValueError("gradients() takes a regression Fit from tabular.fit or tabular.regress")
    if int(f.settings.get("num_estimators", 1)) != 1:
        raise ValueError("GradientExplainer needs exactly one estimator: f1 = f.refit(f.context, num_estimators=1)")
    if f.cache is None:
        raise RuntimeError("this Fit was released; call fit.refit(context) for a new one")
    from sdm.explain import GradientExplainer
    sdm = _sdm()
    dev = device or f.settings.get("device", "cpu")
    df = rows[f.features].reset_index(drop=True)
    if str(dev).startswith("mps"):
        df = df.astype({c: "float32" for c in df.select_dtypes("float64").columns})
    st = sdm.infer_stypes(df, overrides={c: f.stypes[c] for c in f.features if c in f.stypes})
    xq = sdm.TableTensor.from_pandas(df=df, stypes=st, device=dev)
    m = f.model
    m._cache = f.cache
    res = GradientExplainer().explain(m, xq)
    attr = res[0] if isinstance(res, tuple) else res
    names = [str(c) for group in attr.columns.values() for c in group]
    arr = attr.numerical.detach().float().cpu().numpy()
    g = arr[int(round(quantile * 1000)) - 1].reshape(len(df), -1)
    signs, scale = _recipe_numeric(f)
    from sdm.explain.gradient import CaptureInputs

    def captured(d):                                 # the preprocessed block the explainer differentiates
        x = sdm.TableTensor.from_pandas(df=d, stypes=st, device=dev)
        cb = CaptureInputs()
        m.predict(x=x, callbacks=(cb,))
        t, _ = cb.inputs[0]
        return [str(c) for group in t.columns.values() for c in group], t.numerical.detach().float().cpu().numpy()

    cols = [c for c in signs if c in names]
    jac = {}
    for c in cols:                                   # d(preprocessed c) / d(raw c), row by row
        h = 1e-3 * (scale[c] or 1.0)
        n_p, xp = captured(df.assign(**{c: df[c] + h}))
        _, xm = captured(df.assign(**{c: df[c] - h}))
        jac[c] = (xp[:, n_p.index(c)] - xm[:, n_p.index(c)]) / (2 * h)
    m._cache = f.cache
    out = pd.DataFrame({c: g[:, names.index(c)] * jac[c] for c in cols})
    few = [c for c in out.columns if f.context is not None and c in f.context and f.context[c].nunique() <= discrete]
    for c in few:
        out[c] = np.nan
    out.attrs["flipped"] = [c for c, s in signs.items() if s < 0]
    out.attrs["discrete"] = few
    out.attrs["quantile"] = quantile
    return out


# ---------------------------------------------------------------- which context rows a prediction used
_ICL_LAYER = re.compile(r"icl_block\.layers\.(\d+)\.attn\.sdpa$")


def _attention_weights(query, key, attn_mask, scale):
    """softmax(q k^T * scale [+ mask]) averaged over heads, one head at a time (memory):
    query [B, Hq, Q, C] and key [B, Hkv, K, C] as the kernel receives them -> [B, Q, K] on the CPU."""
    torch = _torch()
    with torch.no_grad():
        q, k = query.float(), key.float()
        hq, hk = q.size(-3), k.size(-3)
        sc = scale if scale is not None else q.size(-1) ** -0.5
        acc = None
        for h in range(hq):                          # grouped-query attention: query head h reads key head h // (hq/hk)
            s = (q[..., h, :, :] @ k[..., h // (hq // hk), :, :].transpose(-1, -2)) * sc
            if attn_mask is not None:
                mk = attn_mask[..., h if attn_mask.size(-3) > 1 else 0, :, :]
                s = s.masked_fill(~mk, float("-inf")) if mk.dtype == torch.bool else s + mk
            w = torch.softmax(s, -1)
            acc = w if acc is None else acc + w
        return (acc / hq).cpu()


class _AttentionTap:
    """For the duration of a predict, sdm.nn.attention sees this in place of torch.nn.functional: every
    scaled_dot_product_attention call of an in-context layer is also recorded as attention shares (the query
    scaling sdm applies just before the kernel is included). Predictions are unchanged."""

    def __init__(self, model):
        import sdm.nn.attention as A
        self.A, self.real, self.store, self.current, self.hooks, self.mods = A, A.F, {}, [], [], []
        for name, mod in model.named_modules():
            if isinstance(mod, A.SDPA) and _ICL_LAYER.search(name):
                self.mods.append((mod, mod.backend))
                self.hooks.append(mod.register_forward_pre_hook(self._enter(name), with_kwargs=True))
                self.hooks.append(mod.register_forward_hook(self._leave, with_kwargs=True))
        if not self.mods:
            self.close()
            raise RuntimeError("no in-context attention layers in this model: context_attention() reads Kumo Tabular")

    def _enter(self, name):
        def hook(_mod, _args, _kwargs):
            self.current.append(name)
        return hook

    def _leave(self, _mod, _args, _kwargs, _out):
        self.current.pop()                           # returns None, so the layer's output is kept

    def __enter__(self):
        tap, real = self, self.real

        class _F:
            def __getattr__(self, name):             # every other torch.nn.functional name
                return getattr(real, name)

            @staticmethod
            def scaled_dot_product_attention(query, key, value, attn_mask=None, dropout_p=0.0, is_causal=False,
                                             scale=None, enable_gqa=False, **kw):
                if tap.current:
                    tap.store.setdefault(tap.current[-1], []).append(_attention_weights(query, key, attn_mask, scale))
                return real.scaled_dot_product_attention(query, key, value, attn_mask=attn_mask, dropout_p=dropout_p,
                                                         is_causal=is_causal, scale=scale, enable_gqa=enable_gqa, **kw)
        for mod, _ in self.mods:
            mod.backend = "sdpa"                     # FlashAttention-3 (CUDA) would bypass the recorded call
        self.A.F = _F()
        return self

    def __exit__(self, *exc):
        self.close()
        return False

    def close(self):
        self.A.F = self.real
        for mod, backend in self.mods:
            mod.backend = backend
        for h in self.hooks:
            h.remove()
        self.hooks = []


def _layer_shares(store, n_rows, n_ctx, layer, n_est):
    torch = _torch()
    names = sorted(store, key=lambda n: int(_ICL_LAYER.search(n).group(1)))
    if not names:
        raise RuntimeError("no in-context attention was recorded during predict")

    def one(name):
        w = torch.cat([c.reshape(-1, c.size(-2), c.size(-1)) for c in store[name]])     # [passes, Q, K]
        if w.shape[1:] != (n_rows, n_ctx) or w.size(0) % n_est:  # more than 10 classes: coded passes per estimator
            raise RuntimeError(f"{name}: expected a multiple of {n_est} pass(es) of {n_rows} query x {n_ctx} "
                               f"context rows, got {tuple(w.shape)}")
        return w.mean(0)
    if layer == "mean":
        return torch.stack([one(n) for n in names]).mean(0).numpy()
    return one(names[layer]).numpy()


def context_attention(f: FT.Fit, rows: pd.DataFrame, *, layer=-1, top: int | None = 10,
                      batch: int = 256) -> pd.DataFrame:
    """Which context rows each query row looked at: its attention share on each context row in Kumo Tabular's
    in-context transformer, read at the attention kernel (the softmax of the scaled query-key products, after
    sdm's query scaling), averaged over heads and estimators. layer=-1 is the last in-context layer; pass an
    index, or "mean" for the average over layers. top=k returns each query row's k most-attended context rows
    (query, rank, context_row, share, then the row's features and target; context_row indexes fit.context);
    top=None returns the query x context matrix, each row summing to 1. Attention shows where the model looked,
    not what moved the prediction: check the top rows with context_influence() before you quote one."""
    if f.family != "tabular" or f.context is None:
        raise ValueError("context_attention() takes a Fit from tabular.fit (it needs the context frame)")
    if f.cache is None:
        raise RuntimeError("this Fit was released; call fit.refit(context) for a new one")
    torch = _torch()
    rows = rows.reset_index(drop=True)
    n_ctx, n_est = len(f.context), int(f.settings.get("num_estimators", 1))
    if n_ctx == 1:                                   # sdm skips the kernel for a single key: all attention on it
        W = np.ones((len(rows), 1))
    else:
        blocks = []
        for start in range(0, len(rows), batch):     # small batches: one kernel call per layer and estimator
            part = rows.iloc[start:start + batch]
            with _AttentionTap(f.model) as tap, torch.no_grad():
                f.predict(part, check=False)
            blocks.append(_layer_shares(tap.store, len(part), n_ctx, layer, n_est))
        W = np.concatenate(blocks, 0)
    mat = pd.DataFrame(W, index=rows.index, columns=f.context.index)
    mat.attrs["layer"] = layer
    if top is None:
        return mat
    out, own = [], ("query", "rank", "context_row", "share")
    for qi in range(len(rows)):
        s = mat.iloc[qi].nlargest(min(int(top), n_ctx))
        block = f.context.loc[s.index].reset_index(drop=True)
        block = block.rename(columns={c: f"{c}_value" for c in block.columns if c in own})
        block.insert(0, "share", s.to_numpy())
        block.insert(0, "context_row", s.index.to_numpy())
        block.insert(0, "rank", np.arange(1, len(s) + 1))
        block.insert(0, "query", qi)
        out.append(block)
    res = pd.concat(out, ignore_index=True)
    res.attrs["layer"] = layer
    return res


def context_influence(f: FT.Fit, rows: pd.DataFrame, groups, *, quantile: float = 0.5, label=None,
                      allow=None) -> pd.DataFrame:
    """How much each group of context rows moves each query row's prediction: the prediction on the whole
    context minus the prediction with that group left out. Kumo Tabular is not trained on the context, so
    leaving rows out is a refit on the rest (no training): for this model, context and seed the number is exact
    while the remaining rows keep every feature varying, every class present and every categorical column on the
    same side of 50 categories. Otherwise sdm's recipe changes shape (a constant column is dropped or a category
    count column added, so the column shuffle moves every column, or the class shuffle changes) and the change
    includes that; attrs["recipe_changed"] names those groups. groups: a context column (one group per value,
    missing values as "(missing)"), labels aligned with fit.context's rows, or {name: [context row positions]}.
    Regression reads one quantile (the median by default), classification the probability of `label` (a label
    string, as Probabilities reads it). Returns one row per group: rows_left_out, then one column per query row.
    Leave out groups rather than single rows where rows repeat: one of several near-identical rows moves the
    prediction much less than all of them."""
    if f.family != "tabular" or f.context is None or f._refit is None:
        raise ValueError("context_influence() takes a Fit from tabular.fit (it needs the context frame)")
    if f.task == "classification" and label is None:
        raise ValueError("classification: pass label= (the class whose probability to read)")
    rows = rows.reset_index(drop=True)
    n = len(f.context)

    def by_value(values):
        codes, uniques = pd.factorize(pd.Series(values).reset_index(drop=True), use_na_sentinel=False)
        return {("(missing)" if pd.isna(u) else u): np.flatnonzero(codes == i) for i, u in enumerate(uniques)}

    if isinstance(groups, str):
        sets = by_value(f.context[groups])
    elif isinstance(groups, dict):
        sets = {g: np.asarray(list(v), dtype=int) for g, v in groups.items()}
    else:
        if len(groups) != n:
            raise ValueError(f"groups has {len(groups)} labels; the context has {n} rows")
        sets = by_value(groups)
    for g, idx in sets.items():
        if len(idx) == 0 or len(idx) >= n or idx.min() < 0 or idx.max() >= n or len(set(idx)) != len(idx):
            raise ValueError(f"group {g!r}: needs 1 to {n - 1} distinct context row positions in 0..{n - 1}")

    def reshaped(rest):
        """What leaving the group out changes in sdm's recipe besides the rows (empty when nothing)."""
        out = [c for c in f.features
               if f.context[c].nunique() > 1 and rest[c].nunique() <= 1]                  # dropped as constant
        out += [c for c in f.features if "categorical" in str(f.stypes.get(c, ""))
                and (f.context[c].nunique() >= 50) != (rest[c].nunique() >= 50)]           # category counts
        if f.task == "classification" and rest[f.target].nunique() != f.context[f.target].nunique():
            out.append(f"{f.target} (a class)")
        return out

    missing, changed = [], {}

    def read(out, group=None):
        if f.task == "regression":
            return out[f"q{int(round(quantile * 1000)):03d}"].to_numpy(float)
        if group is not None and str(label) not in out.labels:     # the group held every row of that class:
            missing.append(group)                                     # the refit cannot predict it at all
            return np.zeros(len(rows))
        return np.asarray(out[label], float)                          # the label guard runs on the base read

    base = read(f.predict(rows, allow=allow))        # the range guard runs once, against the whole context
    last, res, t0 = FT.LAST, {}, time.perf_counter()
    try:
        for g, idx in sets.items():
            rest = f.context.drop(index=f.context.index[idx]).reset_index(drop=True)
            if reshaped(rest):
                changed[g] = reshaped(rest)
            sub = f.refit(rest)
            res[g] = base - read(sub.predict(rows, check=False), g)
            sub.release()
    finally:
        FT.LAST = last                               # tools/report.py keeps reading the caller's Fit
    frame = pd.DataFrame(res, index=rows.index).T
    frame.insert(0, "rows_left_out", [len(sets[g]) for g in frame.index])
    frame.attrs.update(quantile=quantile if f.task == "regression" else None, label=label, label_missing=missing,
                       recipe_changed=changed,
                       seconds_per_group=round((time.perf_counter() - t0) / max(len(sets), 1), 3))
    return frame


def report(score: dict, baseline: dict | None, rows_sha: str | None = None,
           baseline_rows_sha: str | None = None, allow=None) -> dict:
    """The only way to print a score: next to its baseline on the same rows."""
    G.enforce(G.baseline_present(score, baseline, rows_sha, baseline_rows_sha), allow)
    return {"kumo": score, "baseline": baseline, "rows_sha": rows_sha}
