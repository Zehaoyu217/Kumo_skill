"""What the skill's own recipes deliver on the Goldman Sachs series, over many rolling origins.

    ~/.venvs/kumo-sdm/bin/python reference.py [--origins every4|bench] [--variants a,b,...] [--seed 0]

Every origin o gives a 12-quarter forecast from the history up to o and the actual drivers of the next 12
quarters (the given scenario). Each variant is scored by MASE (history's mean absolute four-quarter change as
the scale) and MAPE over quarters 1-4, 5-8 and 9-12, next to the simple forecasts. Results append to
results/reference.jsonl. The Kumo calls go through the skill's own wrappers (skills/kumo/tools), guards on.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
SKILL = Path(os.environ.get("KUMO_SKILL", HERE.parents[4] / "skills" / "kumo"))
sys.path.insert(0, str(SKILL / "tools"))
CACHE = Path(os.environ.get("KUMO_CACHE", "~/.cache/kumo-skill")).expanduser() / "gsbench"
H = 12
BUCKETS = {"1-4": (0, 4), "5-8": (4, 8), "9-12": (8, 12)}
STATIONARY = ["spx_ret", "spx_rvol", "nasdaq_ret", "vix_avg", "vix_max", "vix_end", "ust10y_avg", "ust10y_chg",
              "ust2y_avg", "slope_avg", "fedfunds_avg", "baa_spread_avg", "baa_spread_chg", "usd_ret", "wti_ret"]
SMALL = ["vix_avg", "spx_ret", "ust10y_chg", "baa_spread_avg", "slope_avg"]
LEVELS = ["spx_avg", "spx_end", "spx_volume", "usd_avg", "wti_avg"]
DEVICE = os.environ.get("KUMO_DEVICE", "mps")


def load():
    df = pd.read_csv(CACHE / "gs_quarterly.csv")
    df["q"] = df["fiscal_quarter"].astype(int)
    return df


# ---------------------------------------------------------------- frames
def change_frames(df, o, h, drivers, season_lag=True):
    """The skill's layout (reference/explore.md, 'a table of periods with drivers'), one fit per horizon h.
    Row t: target y[t] - y[t-h]; columns: quarter of the year, each driver at t and at t-h, the last change
    before the origin, and the change over the same span one or more whole years back, all known at t-h."""
    y = df["revenue"].to_numpy(float)
    back = 4 * int(np.ceil(h / 4))                    # the nearest whole years at least h back
    first = back + h if season_lag else h + 1

    def frame(ts):
        ts = np.asarray(ts, int)
        out = pd.DataFrame({"q": df["q"].to_numpy()[ts]})
        for c in drivers:
            v = df[c].to_numpy(float)
            out[c], out[f"{c}_h"] = v[ts], v[ts - h]
        out["r1"] = y[ts - h] - y[ts - h - 1]
        if season_lag:
            out["s4"] = y[ts - back] - y[ts - back - h]
        out["y"] = y[ts] - y[ts - h]
        return out
    return frame(np.arange(first, o + 1)), frame([o + h])


def level_frames(df, o, h, drivers):
    y = df["revenue"].to_numpy(float)

    def frame(ts):
        ts = np.asarray(ts, int)
        out = pd.DataFrame({"q": df["q"].to_numpy()[ts]})
        for c in drivers:
            out[c] = df[c].to_numpy(float)[ts]
        out["y_h"], out["y_h1"] = y[ts - h], y[ts - h - 1]
        out["y"] = y[ts]
        return out
    return frame(np.arange(h + 1, o + 1)), frame([o + h])


# ---------------------------------------------------------------- forecasters (o = index of the last history row)
def simple(df, o, name):
    y = df["revenue"].to_numpy(float)[:o + 1]
    return {"naive": np.repeat(y[-1], H), "seasonal_naive": np.tile(y[-4:], 3), "mean_4q": np.repeat(y[-4:].mean(), H),
            "mean_8q": np.repeat(y[-8:].mean(), H), "mean_all": np.repeat(y.mean(), H)}[name]


def ets(df, o):
    from statsmodels.tsa.holtwinters import ExponentialSmoothing
    y = df["revenue"].to_numpy(float)[:o + 1]
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return np.asarray(ExponentialSmoothing(y, trend=None, seasonal="add", seasonal_periods=4).fit().forecast(H))


def ridge_level(df, o, drivers, alpha=10.0):
    """Revenue on the same-quarter drivers and quarter dummies: the scenario does all the work."""
    from sklearn.linear_model import Ridge
    X = pd.concat([df[drivers], pd.get_dummies(df["q"], prefix="q", dtype=float)], axis=1)
    Xc, Xq = X.iloc[:o + 1], X.iloc[o + 1:o + 1 + H]
    mu, sd = Xc.mean(), Xc.std().replace(0, 1.0)
    m = Ridge(alpha=alpha).fit((Xc - mu) / sd, df["revenue"].to_numpy(float)[:o + 1])
    return m.predict((Xq - mu) / sd)


def ridge_change(df, o, drivers, alpha=10.0):
    from sklearn.linear_model import Ridge
    last, out = float(df["revenue"].iloc[o]), np.empty(H)
    for h in range(1, H + 1):
        ctx, qry = change_frames(df, o, h, drivers)
        d = lambda f: pd.concat([pd.get_dummies(f["q"], prefix="q", dtype=float).reindex(columns=[f"q_{k}" for k in (1, 2, 3, 4)], fill_value=0.0),  # noqa: E731
                                 f.drop(columns=["q", "y"])], axis=1)
        Xc, Xq = d(ctx), d(qry)
        mu, sd = Xc.mean(), Xc.std().replace(0, 1.0)
        out[h - 1] = last + float(Ridge(alpha=alpha).fit((Xc - mu) / sd, ctx["y"].to_numpy(float)).predict((Xq - mu) / sd)[0])
    return out


def kumo_change(df, o, drivers, seed=0, allow=None, season_lag=True, estimators=1, info=None):
    import tabular as T
    last = float(df["revenue"].iloc[o])
    med, lo, hi = np.empty(H), np.empty(H), np.empty(H)
    for h in range(1, H + 1):
        ctx, qry = change_frames(df, o, h, drivers, season_lag)
        feats = [c for c in ctx.columns if c != "y"]
        try:
            fit = T.fit(ctx, feats, "y", task="regression", overrides={"q": "categorical"}, device=DEVICE, seed=seed,
                        num_estimators=estimators)
            q = fit.predict(qry, allow=allow)
        except Exception as error:  # a guard, counted by the caller
            if info is not None:
                info.setdefault("errors", []).append(f"h={h}: {type(error).__name__}: {str(error)[:160]}")
            raise
        med[h - 1], lo[h - 1], hi[h - 1] = (last + float(q[c].iloc[0]) for c in ("q500", "q100", "q900"))
    if info is not None:
        info["band80"] = [lo.tolist(), hi.tolist()]
    return med


def kumo_level(df, o, drivers, seed=0, allow=None):
    import tabular as T
    med = np.empty(H)
    for h in range(1, H + 1):
        ctx, qry = level_frames(df, o, h, drivers)
        feats = [c for c in ctx.columns if c != "y"]
        fit = T.fit(ctx, feats, "y", task="regression", overrides={"q": "categorical"}, device=DEVICE, seed=seed)
        med[h - 1] = float(fit.predict(qry, allow=allow)["q500"].iloc[0])
    return med


def kumo_scenario(df, o, drivers, seed=0, allow=None, info=None):
    """One fit: revenue on the same-quarter drivers (no lags of revenue), the 12 scenario rows as the query."""
    import tabular as T
    cols = ["q"] + drivers
    ctx = df.iloc[:o + 1][cols + ["revenue"]].rename(columns={"revenue": "y"})
    qry = df.iloc[o + 1:o + 1 + H][cols]
    fit = T.fit(ctx, cols, "y", task="regression", overrides={"q": "categorical"}, device=DEVICE, seed=seed)
    q = fit.predict(qry, allow=allow)
    if info is not None:
        info["band80"] = [q["q100"].tolist(), q["q900"].tolist()]
    return q["q500"].to_numpy(float)


def chronos(df, o, drivers=None):
    import forecast as F
    y = df["revenue"].to_numpy(float)[:o + 1]
    if drivers:
        X = df[drivers].reset_index(drop=True).astype(float)
        bands = F.chronos2(y, x_hist=X.iloc[:o + 1], x_future=X.iloc[o + 1:o + 1 + H], device=DEVICE)
    else:
        bands = F.chronos2(y, horizon=H, device=DEVICE)
    return np.asarray(F.median(bands), float)


RANGE = {"feature_range": "reference run: the scenario is given, values past the context are scored as they come"}
VARIANTS = {
    "naive": lambda df, o, s, i: simple(df, o, "naive"),
    "seasonal_naive": lambda df, o, s, i: simple(df, o, "seasonal_naive"),
    "mean_4q": lambda df, o, s, i: simple(df, o, "mean_4q"),
    "mean_8q": lambda df, o, s, i: simple(df, o, "mean_8q"),
    "mean_all": lambda df, o, s, i: simple(df, o, "mean_all"),
    "ets": lambda df, o, s, i: ets(df, o),
    "ridge_level_small": lambda df, o, s, i: ridge_level(df, o, SMALL),
    "ridge_level_stationary": lambda df, o, s, i: ridge_level(df, o, STATIONARY),
    "ridge_change_small": lambda df, o, s, i: ridge_change(df, o, SMALL),
    "ridge_change_stationary": lambda df, o, s, i: ridge_change(df, o, STATIONARY),
    # the skill's recipe as written, guards on: any query value outside the context stops it
    "kumo_change_all_guarded": lambda df, o, s, i: kumo_change(df, o, STATIONARY + LEVELS, s, None, info=i),
    "kumo_change_all": lambda df, o, s, i: kumo_change(df, o, STATIONARY + LEVELS, s, RANGE, info=i),
    "kumo_change_stationary": lambda df, o, s, i: kumo_change(df, o, STATIONARY, s, RANGE, info=i),
    "kumo_change_small": lambda df, o, s, i: kumo_change(df, o, SMALL, s, RANGE, info=i),
    "kumo_change_small_4est": lambda df, o, s, i: kumo_change(df, o, SMALL, s, RANGE, estimators=4, info=i),
    "kumo_change_small_nolag": lambda df, o, s, i: kumo_change(df, o, SMALL, s, RANGE, season_lag=False, info=i),
    "kumo_level_small": lambda df, o, s, i: kumo_level(df, o, SMALL, s, RANGE),
    "kumo_scenario_small": lambda df, o, s, i: kumo_scenario(df, o, SMALL, s, RANGE, info=i),
    "kumo_scenario_stationary": lambda df, o, s, i: kumo_scenario(df, o, STATIONARY, s, RANGE, info=i),
    "chronos2_none": lambda df, o, s, i: chronos(df, o),
    "chronos2_small": lambda df, o, s, i: chronos(df, o, SMALL),
    "chronos2_stationary": lambda df, o, s, i: chronos(df, o, STATIONARY),
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--origins", default="every4")
    ap.add_argument("--variants", default=",".join(VARIANTS))
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--tag", default="")
    a = ap.parse_args()
    df = load()
    quarters = list(df["quarter"])
    if a.origins == "bench":
        origins = [quarters.index(q) for q in ("2012Q4", "2015Q4", "2019Q4", "2023Q3")]
    elif a.origins == "every4":
        origins = list(range(quarters.index("2008Q4"), len(df) - H, 4))       # 2008Q4, 2009Q4, ... (fiscal year ends)
        origins += [len(df) - H - 1] if len(df) - H - 1 not in origins else []
    else:
        origins = [quarters.index(q) for q in a.origins.split(",")]
    y = df["revenue"].to_numpy(float)
    out = HERE / "results" / "reference.jsonl"
    out.parent.mkdir(exist_ok=True)
    for name in a.variants.split(","):
        rows, t0 = [], time.time()
        for o in origins:
            scale = float(np.mean(np.abs(y[4:o + 1] - y[:o - 3])))
            actual = y[o + 1:o + 1 + H]
            info = {}
            try:
                pred = np.asarray(VARIANTS[name](df, o, a.seed, info), float)
                e = np.abs(pred - actual)
                r = {"origin": quarters[o], "mase": float(e.mean() / scale), "mape": float(100 * np.mean(e / np.abs(actual))),
                     **{f"mase_{k}": float(e[i:j].mean() / scale) for k, (i, j) in BUCKETS.items()},
                     **{f"mape_{k}": float(100 * np.mean(e[i:j] / np.abs(actual[i:j]))) for k, (i, j) in BUCKETS.items()},
                     "pred": [round(float(v), 1) for v in pred]}
                if "band80" in info:
                    lo, hi = np.asarray(info["band80"][0]), np.asarray(info["band80"][1])
                    r["cover80"] = float(np.mean((actual >= lo) & (actual <= hi)))
            except Exception as error:  # noqa: BLE001
                r = {"origin": quarters[o], "error": f"{type(error).__name__}: {str(error)[:300]}"}
            rows.append(r)
        ok = [r for r in rows if "mase" in r]
        rec = {"time": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "variant": name, "seed": a.seed,
               "tag": a.tag, "origins": [quarters[o] for o in origins], "seconds": round(time.time() - t0, 1),
               "n_ok": len(ok), "n_error": len(rows) - len(ok),
               **{k: float(np.mean([r[k] for r in ok])) for k in (["mase", "mape"] + [f"mase_{b}" for b in BUCKETS] + [f"mape_{b}" for b in BUCKETS]) if ok},
               "rows": rows}
        if any("cover80" in r for r in ok):
            rec["cover80"] = float(np.mean([r["cover80"] for r in ok if "cover80" in r]))
        with open(out, "a") as f:
            f.write(json.dumps(rec) + "\n")
        if ok:
            print(f"{name:28s} ok {len(ok):2d}/{len(rows):2d}  MASE {rec['mase']:.2f}  [{rec['mase_1-4']:.2f} {rec['mase_5-8']:.2f} {rec['mase_9-12']:.2f}]  "
                  f"MAPE {rec['mape']:.0f}% [{rec['mape_1-4']:.0f} {rec['mape_5-8']:.0f} {rec['mape_9-12']:.0f}]"
                  + (f"  cover80 {rec['cover80']:.2f}" if "cover80" in rec else "") + f"  {rec['seconds']}s", flush=True)
        else:
            print(f"{name:28s} ok 0/{len(rows)}  first error: {rows[0].get('error', '')[:260]}", flush=True)


if __name__ == "__main__":
    main()
