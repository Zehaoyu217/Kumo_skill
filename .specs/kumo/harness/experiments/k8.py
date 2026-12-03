"""Round-8 experiments: the route's series claims on a real series (K1-45: Goldman Sachs' FICC + Equities net
revenues with 15 market drivers), a rule for which forecast to ship (K1-46 on that series, K1-47 where the model
truly wins), and what the report's folds say about rows in time order (K1-48).
Same return shape as k1.py: {"data_sha", "arms": {arm: run_arm(...)}, "baseline"}.

K1-45 and K1-46 need the series itself: $KUMO_CACHE/gsbench/gs_quarterly.csv, built by bench/gs (fetch_filings,
extract_snippets, the two reader passes, assemble, fetch_macro, build_dataset). Without it they are skipped.
"""
from __future__ import annotations

import json
import os
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge

HARNESS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HARNESS))
sys.path.insert(0, str(HARNESS.parents[2] / "skills" / "kumo" / "tools"))
import generators as GEN  # noqa: E402
import kb  # noqa: E402
from experiments import common as C  # noqa: E402
from experiments.k1 import fixed, run_arm  # noqa: E402

GS_FILE = Path(os.environ.get("KUMO_CACHE", "~/.cache/kumo-skill")).expanduser() / "gsbench" / "gs_quarterly.csv"
RANGE_OK = {"feature_range": "round 8 scores each origin as it comes; the range guard has K1-23"}
BLOCKS = {"1_4": (0, 4), "5_8": (4, 8), "9_12": (8, 12)}


def gs(spec):
    df = pd.read_csv(GS_FILE)
    df["q"] = df["fiscal_quarter"].astype(int).astype(str)
    return df, list(spec["generator"]["drivers"])


def _scores(m, pred, actual, scale):
    e = np.abs(np.asarray(pred, float) - actual)
    m["mase"] = float(e.mean() / scale)
    m["mape"] = float(100 * np.mean(e / np.abs(actual)))
    for k, (i, j) in BLOCKS.items():
        m[f"mase_{k}"] = float(e[i:j].mean() / scale)


# ---------------------------------------------------------------- K1-45 the route's claims on a real series
def _change_frames(df, drivers, o, h):
    """K1-43's layout for a quarterly series: row t has y[t] - y[t-h] as target, the quarter of the year, each
    driver at t and at t-h, y[t-h] - y[t-h-1], and the h-quarter change that ended the nearest whole years at
    least h quarters back. o is the index of the last history row; the query is row o + h."""
    y = df["revenue"].to_numpy(float)
    back = 4 * int(np.ceil(h / 4))

    def frame(ts):
        ts = np.asarray(ts, int)
        out = pd.DataFrame({"q": df["q"].to_numpy()[ts]})
        for c in drivers:
            v = df[c].to_numpy(float)
            out[c], out[f"{c}_h"] = v[ts], v[ts - h]
        out["r1"] = y[ts - h] - y[ts - h - 1]
        out["s4"] = y[ts - back] - y[ts - back - h]
        out["y"] = y[ts] - y[ts - h]
        return out
    return frame(np.arange(back + h, o + 1)), frame([o + h])


def kumo_change(df, drivers, o, H, a, seed=0):
    import tabular as T
    last = float(df["revenue"].iloc[o])
    med, lo, hi = np.empty(H), np.empty(H), np.empty(H)
    for h in range(1, H + 1):
        ctx, qry = _change_frames(df, drivers, o, h)
        feats = [c for c in ctx.columns if c != "y"]
        fit = T.fit(ctx, feats, "y", task="regression", overrides={"q": "categorical"}, size=a.get("size", "large"),
                    num_estimators=a.get("num_estimators", 1), seed=seed, device=C.DEVICE)
        q = fit.predict(qry, allow=RANGE_OK)
        med[h - 1], lo[h - 1], hi[h - 1] = (last + float(q[c].iloc[0]) for c in ("q500", "q100", "q900"))
    return med, lo, hi


def kumo_level(df, drivers, o, H, a, seed=0):
    import tabular as T
    cols = ["q"] + drivers
    ctx = df.iloc[:o + 1][cols].assign(y=df["revenue"].to_numpy(float)[:o + 1]).reset_index(drop=True)
    fit = T.fit(ctx, cols, "y", task="regression", overrides={"q": "categorical"}, size=a.get("size", "large"),
                num_estimators=a.get("num_estimators", 1), seed=seed, device=C.DEVICE)
    q = fit.predict(df.iloc[o + 1:o + 1 + H][cols].reset_index(drop=True), allow=RANGE_OK)
    return q["q500"].to_numpy(float), q["q100"].to_numpy(float), q["q900"].to_numpy(float)


def _chronos(df, drivers, o, H, cov):
    import forecast as F
    y = df["revenue"].to_numpy(float)[:o + 1]
    if cov:
        X = df[drivers].astype(float).reset_index(drop=True)
        bands = F.chronos2(y, x_hist=X.iloc[:o + 1], x_future=X.iloc[o + 1:o + 1 + H], device=C.DEVICE)
    else:
        bands = F.chronos2(y, horizon=H, device=C.DEVICE)
    return np.asarray(F.median(bands), float)


def _ridge_level(df, drivers, o, H):
    X = pd.concat([df[drivers].astype(float), pd.get_dummies(df["q"], prefix="q", dtype=float)], axis=1)
    Xc, Xq = X.iloc[:o + 1], X.iloc[o + 1:o + 1 + H]
    mu, sd = Xc.mean(), Xc.std().replace(0, 1.0)
    return Ridge(alpha=10.0).fit((Xc - mu) / sd, df["revenue"].to_numpy(float)[:o + 1]).predict((Xq - mu) / sd)


def _ets(y, H):
    from statsmodels.tsa.holtwinters import ExponentialSmoothing
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return np.asarray(ExponentialSmoothing(y, trend=None, seasonal="add", seasonal_periods=4).fit().forecast(H))


def k8_45(spec, cell, opts):
    df, drivers = gs(spec)
    H = int(spec["generator"]["horizon"])
    o = list(df["quarter"]).index(cell["origin"])
    y = df["revenue"].to_numpy(float)
    actual, scale = y[o + 1:o + 1 + H], float(np.mean(np.abs(y[4:o + 1] - y[:o - 3])))

    def banded(fn):
        def f(m, a):
            med, lo, hi = fn(df, drivers, o, H, a)
            _scores(m, med, actual, scale)
            m["cover80"] = float(np.mean((actual >= lo) & (actual <= hi)))
        return f
    point = lambda fn: (lambda m, a: _scores(m, fn(), actual, scale))                          # noqa: E731
    paths = {"kumo_change": banded(kumo_change), "kumo_level": banded(kumo_level),
             "chronos2_cov": point(lambda: _chronos(df, drivers, o, H, True)),
             "chronos2_none": point(lambda: _chronos(df, drivers, o, H, False)),
             "ridge_level": point(lambda: _ridge_level(df, drivers, o, H)),
             "seasonal_naive": point(lambda: np.tile(y[o - 3:o + 1], 3)[:H]),
             "mean_8q": point(lambda: np.repeat(y[o - 7:o + 1].mean(), H)),
             "ets": point(lambda: _ets(y[:o + 1], H))}
    arms = {}
    for name in spec["arms"]:
        a = dict(spec["arms"][name])

        def f(m, a=a, name=name):
            with C.timed(m):
                paths[name](m, a)
        arms[name] = run_arm(a, f)
    return {"data_sha": kb.data_sha(df[["quarter", "revenue"] + drivers]), "arms": arms,
            "baseline": {k: arms[k]["metrics"].get("mase") for k in ("seasonal_naive", "mean_8q")}}


# ---------------------------------------------------------------- K1-46, K1-47 which forecast to ship
def _ship(bt, final, actual, scale, extra=None):
    """Hidden MASE of what each rule ships, from one tools/series.py backtest and its final forecasts."""
    out = {}
    for name, rule in (("gate", "gate"), ("gate_blend", "gate_blend")):
        v = bt.verdict(rule)
        path = (final[v["default"]] + final[v["model"]]) / 2 if v["ship"] == "blend" else final[v["shipped"]]
        out[name] = (path, v["ship"], v["shipped"])
    v = bt.verdict("gate")
    table = bt.table()
    best = table.loc[table["origins"] == len(bt.origins)].iloc[0]["forecast"]
    out["lowest_mean"] = (final[best], "model" if bt.kind[best] != "simple" else "baseline", best)
    out["always_model"] = (final[v["model"]], "model", v["model"])
    out["always_baseline"] = (final[v["default"]], "baseline", v["default"])
    for k, p in (extra or {}).items():
        out[k] = (p, "model", k)
    base = float(np.mean(np.abs(out["always_baseline"][0] - actual)) / scale)
    res = {}
    for name, (path, ship, shipped) in out.items():
        e = float(np.mean(np.abs(np.asarray(path, float) - actual)) / scale)
        res[name] = {"mase": e, "excess_over_default": e - base, "shipped_model": float(ship == "model"), "shipped": shipped,
                     "verdict_gain": v.get("gain"), "verdict_se": v.get("se"), "backtest_origins": len(bt.origins)}
    return res


def k8_46(spec, cell, opts):
    import series as S
    df, drivers = gs(spec)
    H, s = int(spec["generator"]["horizon"]), int(spec["generator"]["season"])
    o = list(df["quarter"]).index(cell["origin"])
    y = df["revenue"].to_numpy(float)
    actual, scale = y[o + 1:o + 1 + H], float(np.mean(np.abs(y[4:o + 1] - y[:o - 3])))
    X = df[drivers].astype(float).iloc[:o + 1 + H]
    bt = S.backtest(y[:o + 1], X, horizon=H, season=s, period=df["q"].to_numpy()[:o + 1 + H], device=C.DEVICE)
    recipe = kumo_change(df, drivers, o, H, {})[0]
    res = _ship(bt, bt.final, actual, scale, {"always_recipe": recipe})
    arms = {name: fixed(dict(spec["arms"][name]), res[name]) for name in spec["arms"]}
    return {"data_sha": kb.data_sha(df[["quarter", "revenue"] + drivers].iloc[:o + 1 + H]), "arms": arms,
            "baseline": {"always_baseline": res["always_baseline"]["mase"]}}


def k8_47(spec, cell, opts):
    import series as S
    g = spec["generator"]
    df, _ = GEN.make_driver_series(n_months=g["n_months"], seed=cell["seed"], shape=g["shape"])
    n, H, s = int(g["history"]), int(g["horizon"]), int(g["season"])
    y = df["y"].to_numpy(float)
    actual, scale = y[n:n + H], float(np.mean(np.abs(y[s:n] - y[:n - s])))
    bt = S.backtest(y[:n], df[["x1", "x2"]].iloc[:n + H], horizon=H, season=s, period=df["month"].to_numpy()[:n + H],
                    models=["tabular_change", "tabular_level", "chronos2_cov"], device=C.DEVICE)
    res = _ship(bt, bt.final, actual, scale)
    arms = {name: fixed(dict(spec["arms"][name]), res[name]) for name in spec["arms"]}
    return {"data_sha": kb.data_sha(df), "arms": arms, "baseline": {"always_baseline": res["always_baseline"]["mase"]}}


# ---------------------------------------------------------------- K1-48 the report's folds on rows in time order
def k8_48(spec, cell, opts):
    import report as R
    import tabular as T
    g = spec["generator"]
    df = GEN.make_persistent_series(n=g["n"], seed=cell["seed"])
    n = int(g["n"]) - int(g["horizon"])
    cols = ["q", "x1", "x2"]
    ctx, fut = df.iloc[:n].reset_index(drop=True), df.iloc[n:].reset_index(drop=True)
    a = dict(spec["arms"]["report"])
    size = "small" if opts["pass"] == "first" else a.get("size", "large")

    def f(m):
        with C.timed(m):
            fit = T.fit(ctx, cols, "y", task="regression", overrides={"q": "categorical"}, size=size,
                        num_estimators=a.get("num_estimators", 1), seed=cell["seed"], device=C.DEVICE)
            pred = fit.predict(fut, allow=RANGE_OK)["q500"].to_numpy(float)
            m["future_mae"] = float(np.mean(np.abs(pred - fut["y"].to_numpy(float))))
            for name, kw in (("random", {"time": False}), ("time", {"time": np.arange(n)})):
                P = R.collect(fit, budget="quick", **kw)
                acc = P["accuracy"]
                maes = [fo["models"]["Kumo"]["mae"] for fo in acc["folds"]]
                m[f"{name}_how"] = acc["how"]
                m[f"{name}_mae"] = float(np.mean(maes))
                m[f"{name}_over_future"] = m[f"{name}_mae"] / m["future_mae"]
                top = (P.get("importance") or {}).get("features") or [{}]
                m[f"{name}_top_driver"] = top[0].get("feature")
            m["null_top_random"] = float(m["random_top_driver"] == "x2")
            m["true_top_time"] = float(m["time_top_driver"] == "x1")
            m["true_top_random"] = float(m["random_top_driver"] == "x1")
            m["guard_fires"] = not __import__("guards").row_order(ctx[cols + ["y"]])["ok"]
    return {"data_sha": kb.data_sha(df), "arms": {"report": run_arm(a, f)}, "baseline": None}


# ---------------------------------------------------------------- K1-49 the same on the real table
def k8_49(spec, cell, opts):
    """r2: one fit per origin, three reports (shuffled folds, expanding time folds, recent time folds), each against
    the MAE of that fit on the next 12 quarters and against what it claims."""
    import guards as G
    import report as R
    import tabular as T
    df, drivers = gs(spec)
    H = int(spec["generator"]["horizon"])
    o = list(df["quarter"]).index(cell["origin"])
    cols = ["q"] + drivers
    y = df["revenue"].to_numpy(float)
    ctx = df.iloc[:o + 1][cols].assign(y=y[:o + 1]).reset_index(drop=True)
    fut = df.iloc[o + 1:o + 1 + H][cols].reset_index(drop=True)
    actual = y[o + 1:o + 1 + H]
    slow = {c for c in drivers if abs(np.corrcoef(ctx[c].to_numpy(float)[1:], ctx[c].to_numpy(float)[:-1])[0, 1]) >= 0.9}
    a = dict(spec["arms"]["report"])
    out = {"report": {}, "shuffled": {}, "expanding": {}, "recent": {}}
    err = None
    try:
        fit = T.fit(ctx, cols, "y", task="regression", overrides={"q": "categorical"}, size=a.get("size", "large"),
                    num_estimators=a.get("num_estimators", 1), seed=0, device=C.DEVICE)
        pred = fit.predict(fut, allow=RANGE_OK)["q500"].to_numpy(float)
        future = float(np.mean(np.abs(pred - actual)))
        mean8 = float(np.mean(np.abs(y[o - 7:o + 1].mean() - actual)))
        schemes = {"shuffled": {"time": False}, "expanding": {"time": np.arange(len(ctx)), "time_folds": "expanding"},
                   "recent": {"time": np.arange(len(ctx)), "time_folds": "recent"}}
        for name, kw in schemes.items():
            P = R.collect(fit, budget="quick", **kw)
            acc = P["accuracy"]
            mae = float(np.mean([fo["models"]["Kumo"]["mae"] for fo in acc["folds"]]))
            best = next((p for p in acc["paired"] if p["baseline"] == acc["best_baseline"]), None)
            top = ((P.get("importance") or {}).get("features") or [{}])[0].get("feature")
            out[name] = {"how": acc["how"], "mae": mae, "ratio": mae / future, "abs_log": float(abs(np.log(mae / future))),
                         "claims_win": float(bool(best and best["hi"] is not None and best["hi"] < 0)),
                         "best_baseline": acc["best_baseline"], "top_driver": top, "top_slow": float(top in slow)}
        m = out["report"]                                   # r1's metrics, time = the expanding folds
        m.update(future_mae=future, random_mae=out["shuffled"]["mae"], time_mae=out["expanding"]["mae"],
                 random_over_future=out["shuffled"]["ratio"], time_over_future=out["expanding"]["ratio"],
                 random_over_time=out["shuffled"]["mae"] / out["expanding"]["mae"],
                 random_top_driver=out["shuffled"]["top_driver"], time_top_driver=out["expanding"]["top_driver"],
                 guard_fires=not G.row_order(ctx)["ok"], future_beats_mean8=float(future < 0.9 * mean8),
                 future_mean8_mae=mean8, slow_columns=sorted(slow))
    except Exception as error:  # noqa: BLE001
        err = f"{type(error).__name__}: {str(error)[:600]}"
    arms = {name: {"arm": dict(spec["arms"][name]), "metrics": m, "warnings": [], "error": err} for name, m in out.items()}
    return {"data_sha": kb.data_sha(df[["quarter", "revenue"] + drivers].iloc[:o + 1 + H]), "arms": arms, "baseline": None}


# ---------------------------------------------------------------- K1-50 the ship rule in the benchmark's sessions
def _simple_shaped(v):
    """Flat, or the same four values repeated: the two shapes of tools/series.py's simple forecasts over 12 quarters."""
    v = np.asarray(v, float)
    tol = max(1.0, 0.002 * float(np.abs(v).mean()))
    if float(np.ptp(v)) <= tol:
        return "flat"
    return "seasonal" if all(abs(v[i] - v[i - 4]) <= tol for i in range(4, len(v))) else None


def k8_50(spec, cell, opts):
    """One benchmark session: what it shipped against the simple forecast it averaged with (2 * shipped - Kumo)."""
    from io import StringIO
    g = spec["generator"]
    arm, rep, task = cell["session"].split("/")
    df, _ = gs({"generator": {"drivers": []}})
    o = list(df["quarter"]).index(g["origins"][task])
    H = int(g["horizon"])
    y = df["revenue"].to_numpy(float)
    actual, scale = y[o + 1:o + 1 + H], float(np.mean(np.abs(y[4:o + 1] - y[:o - 3])))
    last = None
    for line in (HARNESS / g["records"]).read_text().splitlines():
        r = json.loads(line)
        if (r["arm"], str(r["rep"]), r["task"]) == (arm, rep, task):
            last = r
    m = {"delivered": 0.0, "averaged": None, "mase": None, "kumo_mase": None, "partner_mase": None, "excess_over_partner": None,
         "worse_by_0_1": None, "partner_shape": None}
    text = ((last or {}).get("files") or {}).get("out/forecast.csv")
    sha = kb.data_sha(pd.DataFrame({"quarter": df["quarter"].iloc[o + 1:o + 1 + H].to_numpy(), "revenue": actual}))
    if text:
        p = pd.read_csv(StringIO(text))
        p["quarter"] = p["quarter"].astype(str).str.strip()
        t = pd.DataFrame({"quarter": df["quarter"].iloc[o + 1:o + 1 + H].to_numpy()}).merge(p, on="quarter", how="left")
        if t["revenue_pred"].notna().all():
            def mase(v):
                return float(np.abs(np.asarray(v, float) - actual).mean() / scale)
            m.update(delivered=1.0, averaged=0.0, mase=mase(t["revenue_pred"]))
            if "kumo_pred" in t and t["kumo_pred"].notna().all():
                m["kumo_mase"] = mase(t["kumo_pred"])
                partner = 2 * t["revenue_pred"].to_numpy(float) - t["kumo_pred"].to_numpy(float)
                shape = _simple_shaped(partner)
                if float(np.abs(t["revenue_pred"] - t["kumo_pred"]).max()) >= 0.5 and shape:
                    d = m["mase"] - mase(partner)
                    m.update(averaged=1.0, partner_mase=mase(partner), excess_over_partner=d, worse_by_0_1=float(d > 0.1),
                             partner_shape=shape)
    return {"data_sha": sha, "arms": {"session": fixed(dict(spec["arms"]["session"]), m)}, "baseline": None}


# ---------------------------------------------------------------- K1-51 the averaging rule with few backtest origins
def _k46_rule(bt, rule):
    """K1-46's rule from a backtest's per-origin scores: (ship, default, model). Written out here, not read from
    the tool's verdict, so that a later change to the tool does not change what this experiment measures."""
    m = {n: bt.per_origin(n) for n in bt.names}
    simple = [n for n in bt.names if bt.kind[n] == "simple"]
    models = [n for n in bt.names if bt.kind[n] != "simple" and not np.isnan(m[n]).any() and not np.isnan(bt.final[n]).any()]
    default = min(simple, key=lambda n: float(np.mean(m[n])))
    model = min(models, key=lambda n: float(np.mean(m[n])))
    d = m[model] - m[default]
    gain, se = float(np.mean(d)), float(np.std(d, ddof=1) / np.sqrt(len(d)))
    if gain < -2 * se:
        return "model", default, model, gain, se
    if rule == "gate_blend" and gain <= 2 * se:
        return "blend", default, model, gain, se
    return "baseline", default, model, gain, se


def k8_51(spec, cell, opts):
    import series as S
    df, drivers = gs(spec)
    g = spec["generator"]
    H, s = int(g["horizon"]), int(g["season"])
    o = list(df["quarter"]).index(cell["origin"])
    y = df["revenue"].to_numpy(float)
    actual, scale = y[o + 1:o + 1 + H], float(np.mean(np.abs(y[4:o + 1] - y[:o - 3])))
    period = df["q"].to_numpy()
    setups = {"short": (o + 1 - int(g["short_history"]), {}), "full": (0, {}),
              "dense": (0, {"step": int(g["dense_step"]), "max_origins": int(g["dense_max_origins"])})}
    out, err = {}, {}
    for name, (start, kw) in setups.items():
        try:
            bt = S.backtest(y[start:o + 1], df[drivers].astype(float).iloc[start:o + 1 + H], horizon=H, season=s,
                            period=period[start:o + 1 + H], device=C.DEVICE, **kw)
            mase = lambda path: float(np.mean(np.abs(np.asarray(path, float) - actual)) / scale)   # noqa: E731
            base = None
            for arm, rule in (("baseline", None), ("gate", "gate"), ("blend", "gate_blend")):
                how, default, model, gain, se = _k46_rule(bt, rule or "gate")
                if rule is None:
                    how = "baseline"
                path = (bt.final[default] + bt.final[model]) / 2 if how == "blend" else bt.final[model if how == "model" else default]
                e = mase(path)
                base = e if arm == "baseline" else base
                out[f"{name}_{arm}"] = {"mase": e, "excess_over_default": e - base, "shipped_model": float(how == "model"),
                                        "averaged": float(how == "blend"), "default": default, "model": model,
                                        "verdict_gain": gain, "verdict_se": se, "backtest_origins": len(bt.origins),
                                        "history": len(bt.y), "model_mase": mase(bt.final[model])}
        except Exception as error:  # noqa: BLE001
            err[name] = f"{type(error).__name__}: {str(error)[:600]}"
    arms = {}
    for name in spec["arms"]:
        e = err.get(name.split("_")[0])
        arms[name] = {"arm": dict(spec["arms"][name]), "metrics": out.get(name, {}), "warnings": [], "error": e}
    return {"data_sha": kb.data_sha(df[["quarter", "revenue"] + drivers].iloc[:o + 1 + H]), "arms": arms, "baseline": None}


# ---------------------------------------------------------------- K1-52 the bar's standard error and the origins' spacing
_K52 = {}                                                # model -> (origins, per-origin MASE by forecast): one backtest, five cells


def _acov(d, k):
    m = d.mean()
    return float(((d[k:] - m) * (d[:len(d) - k] - m)).sum() / len(d))


def _long_run_se(d, lags):
    """Newey-West standard error of the mean of d: Bartlett weights over `lags` autocovariances."""
    v = _acov(d, 0) + 2 * sum((1 - k / (lags + 1)) * _acov(d, k) for k in range(1, lags + 1))
    return float(np.sqrt(max(v, 0.0) / len(d)))


def k8_52(spec, cell, opts):
    import series as S
    df, drivers = gs(spec)
    g = spec["generator"]
    H, s = int(g["horizon"]), int(g["season"])
    model, simple = cell["model"], cell["simple"]
    if model not in _K52:
        bt = S.backtest(df["revenue"].to_numpy(float), df[drivers].astype(float), horizon=H, season=s, models=[model],
                        step=1, max_origins=400, period=df["q"].to_numpy(), device=C.DEVICE)
        _K52[model] = (list(bt.origins), {k: bt.per_origin(k) for k in (*S.SIMPLE, model)})
    origins, per = _K52[model]
    d_all = per[model] - per[simple]
    out = {}
    for name, a in spec["arms"].items():
        step, R = int(a["spacing"]), int(a["window"])
        idx = np.arange(len(origins))[::-1][::step][::-1]            # every step-th origin, counted back from the latest
        idx = idx[~np.isnan(d_all[idx])]                             # the model did not run there
        d, o = d_all[idx], [origins[i] for i in idx]
        count = (lambda oo: float(len(oo))) if a["count"] == "plain" else (lambda oo: S.counted_origins(oo, s, H))
        se = float(np.std(d, ddof=1) / np.sqrt(count(o)))
        long_run = _long_run_se(d, int(np.ceil(H / step)) - 1)
        hit = n = 0
        for end in range(R, len(d) + 1):
            w = d[end - R:end]
            hit += bool(abs(w.mean() - d.mean()) <= 2 * np.std(w, ddof=1) / np.sqrt(count(o[end - R:end])))
            n += 1
        out[name] = {"over_long_run": se / long_run if long_run > 0 else None, "cover": hit / n if n else None, "se": se,
                     "long_run_se": long_run, "origins": len(d), "windows": n, "mean_diff": float(d.mean()),
                     "lag1": _acov(d, 1) / _acov(d, 0)}
    arms = {name: fixed(dict(spec["arms"][name]), out[name]) for name in spec["arms"]}
    return {"data_sha": kb.data_sha(df[["quarter", "revenue"] + drivers]), "arms": arms, "baseline": None}


REGISTRY = {"K1-45": k8_45, "K1-46": k8_46, "K1-47": k8_47, "K1-48": k8_48, "K1-49": k8_49, "K1-50": k8_50, "K1-51": k8_51,
            "K1-52": k8_52}
