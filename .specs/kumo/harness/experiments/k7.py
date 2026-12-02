"""Round-7 experiments: which context rows a Kumo Tabular prediction used (tabular.context_attention and
tabular.context_influence, K1-41 and K1-42), and Kumo Tabular on lag columns for one monthly series whose drivers
have given future paths, against Chronos-2, a ridge and the usual baselines (K1-43, K1-44).
Same return shape as k1.py: {"data_sha", "arms": {arm: run_arm(...)}, "baseline"}.
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import spearmanr
from sklearn.linear_model import Ridge

HARNESS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HARNESS))
sys.path.insert(0, str(HARNESS.parents[2] / "skills" / "kumo" / "tools"))
import generators as GEN  # noqa: E402
import kb  # noqa: E402
from experiments import common as C  # noqa: E402
from experiments.k1 import PANEL_OV, arm_cfg, fixed, panel, run_arm  # noqa: E402

RANGE_OK = {"feature_range": "round-7 attribution reads test rows; whether they sit in range is not the question"}


# ---------------------------------------------------------------- K1-41, K1-42 context attribution
def _first_quarter_rows(qry, n):
    """One query row per line at the first test quarter, lines in order, the first n lines."""
    first = qry["quarter_end"].min()
    return qry[qry["quarter_end"] == first].sort_values("line").head(n).reset_index(drop=True)


def _fit(ctx, a, seed):
    import tabular as T
    return T.fit(ctx, GEN.FEATS, "y", task="regression", overrides=PANEL_OV, size=a["size"],
                 num_estimators=a["num_estimators"], seed=seed, device=C.DEVICE)


def k7_41(spec, cell, opts):
    """Three planted look-alikes per query row: found by attention, by leaving groups out, and leave-one-out."""
    import tabular as T
    seed = cell["seed"]
    a = arm_cfg(spec, "kumo", opts)
    _, _, ctx, qry, _ = panel(spec, seed)
    rows = _first_quarter_rows(qry, a["query_rows"])
    rng = np.random.default_rng(5000 + seed)
    num = [c for c in GEN.FEATS if c not in PANEL_OV]
    n, k = len(ctx), int(a["planted"])
    shift = float(a["shift_sd"]) * float(ctx["y"].std())
    planted = np.arange(n, n + k)
    labels = np.r_[ctx["line"].to_numpy(dtype=object), np.array(["planted"] * k, dtype=object)]

    def f(m):
        per = {key: [] for key in ("shift_share", "planted_top3", "planted_lift", "planted_group_top1",
                                   "loo_one_over_group", "attention_seconds", "seconds_per_group")}
        with C.timed(m):
            base = _fit(ctx, a, seed)
            p_base = base.predict(rows, check=False)["q500"].to_numpy(float)
            base.release()
            for i in range(len(rows)):
                r = rows.iloc[[i]]
                plants = pd.concat([r] * k, ignore_index=True)
                for c in num:
                    plants[c] = plants[c].to_numpy(float) + rng.normal(0, a["jitter_sd"] * float(ctx[c].std()), k)
                plants["y"] = float(r["y"].iloc[0]) + shift
                fp = _fit(pd.concat([ctx, plants[ctx.columns]], ignore_index=True), a, seed)
                p_plant = float(fp.predict(r, check=False)["q500"].iloc[0])
                t0 = time.perf_counter()
                att = T.context_attention(fp, r, top=None).iloc[0].to_numpy(float)
                per["attention_seconds"].append(time.perf_counter() - t0)
                top = np.argsort(-att)[:k]
                per["shift_share"].append((p_plant - p_base[i]) / shift)
                per["planted_top3"].append(len(set(top.tolist()) & set(planted.tolist())) / k)
                per["planted_lift"].append(float(att[planted].sum()) / (k / (n + k)))
                groups = T.context_influence(fp, r, labels, allow=RANGE_OK)
                per["seconds_per_group"].append(groups.attrs["seconds_per_group"])
                per["planted_group_top1"].append(float(groups[0].abs().idxmax() == "planted"))
                one = T.context_influence(fp, r, {"one": [n]}, allow=RANGE_OK)
                per["loo_one_over_group"].append(
                    abs(float(one.loc["one", 0])) / max(abs(float(groups.loc["planted", 0])), 1e-12))
                fp.release()
        m.update({key: float(np.mean(v)) for key, v in per.items()})
        m["per_row"] = {key: [round(float(x), 6) for x in v] for key, v in per.items()}
        m.update(query_rows=len(rows), shift=round(shift, 6), context_rows=n)

    return {"data_sha": kb.data_sha(ctx[GEN.FEATS + ["y"]]), "arms": {"kumo": run_arm(a, f)}, "baseline": None}


def k7_42(spec, cell, opts):
    """Natural rows: attended against random leave-one-out, rank agreement, the own line among the 12."""
    import tabular as T
    seed = cell["seed"]
    a = arm_cfg(spec, "kumo", opts)
    _, _, ctx, qry, _ = panel(spec, seed)
    rows = _first_quarter_rows(qry, a["query_rows"])
    rng = np.random.default_rng(6000 + seed)
    n = len(ctx)
    n_top, n_rand = int(spec["arms"]["attended"]["rows"]), int(spec["arms"]["random"]["rows"])
    line_of = ctx["line"].to_numpy()

    def f(m):
        per = {key: [] for key in ("att_abs", "rand_abs", "spearman", "spearman_top", "own_line_top1",
                                   "own_line_lift", "attention_seconds", "seconds_per_group")}
        with C.timed(m):
            fit = _fit(ctx, a, seed)
            for i in range(len(rows)):
                r = rows.iloc[[i]]
                t0 = time.perf_counter()
                att = T.context_attention(fit, r, top=None).iloc[0].to_numpy(float)
                per["attention_seconds"].append(time.perf_counter() - t0)
                top = np.argsort(-att)[:n_top].astype(int)
                rand = rng.choice(np.setdiff1d(np.arange(n), top), n_rand, replace=False).astype(int)
                cand = np.r_[top, rand]
                loo = T.context_influence(fit, r, {int(j): [int(j)] for j in cand}, allow=RANGE_OK)
                per["seconds_per_group"].append(loo.attrs["seconds_per_group"])
                d = loo[0].abs()
                per["att_abs"].append(float(d.loc[top].mean()))
                per["rand_abs"].append(float(d.loc[rand].mean()))
                rho = spearmanr(att[cand], d.loc[cand].to_numpy(float))[0]       # the 20 rows: mostly the split
                per["spearman"].append(float(rho) if np.isfinite(rho) else np.nan)
                rho = spearmanr(att[top], d.loc[top].to_numpy(float))[0]         # within the 10 most-attended
                per["spearman_top"].append(float(rho) if np.isfinite(rho) else np.nan)
                lines = T.context_influence(fit, r, "line", allow=RANGE_OK)[0].abs()
                own = r["line"].iloc[0]
                per["own_line_top1"].append(float(lines.idxmax() == own))
                per["own_line_lift"].append(float(att[line_of == own].sum()) / float(np.mean(line_of == own)))
            fit.release()
        m.update({key: float(np.nanmean(v)) for key, v in per.items()})
        m["per_row"] = {key: [round(float(x), 6) for x in v] for key, v in per.items()}
        m.update(query_rows=len(rows), context_rows=n)

    res = run_arm(a, f)

    def part(name, key):
        cfg = dict(spec["arms"][name], size=a["size"])
        if res["error"] or key not in res["metrics"]:
            return {"arm": cfg, "metrics": {}, "warnings": [], "error": res["error"] or f"{key} not computed"}
        return fixed(cfg, {"loo_abs": res["metrics"][key]})

    return {"data_sha": kb.data_sha(ctx[GEN.FEATS + ["y"]]),
            "arms": {"attended": part("attended", "att_abs"), "random": part("random", "rand_abs"), "kumo": res},
            "baseline": None}


# ---------------------------------------------------------------- K1-43, K1-44 one series with given drivers
SERIES_OV = {"month": "categorical"}
CHANGE_COLS = ["month", "x1", "x2", "x1_h", "x2_h", "r1", "s12"]
LEVEL_COLS = ["month", "x1", "x2", "x1_h", "x2_h", "y_h", "y_h1", "y_12"]


def _horizon_frames(df, o, h, target):
    """Direct forecast for horizon h from origin o (history y[:o]): context = every t with 12 + h <= t < o, query =
    the one row t = o + h - 1. Columns use y only up to t - h (at most o - 1 for the query) and the drivers' paths."""
    y, x1, x2, mon = (df[c].to_numpy() for c in ("y", "x1", "x2", "month"))

    def frame(ts):
        ts = np.asarray(ts, dtype=int)
        out = pd.DataFrame({"month": mon[ts], "x1": x1[ts], "x2": x2[ts], "x1_h": x1[ts - h], "x2_h": x2[ts - h]})
        if target == "change":
            out["r1"] = y[ts - h] - y[ts - h - 1]
            out["s12"] = y[ts - 12] - y[ts - 12 - h]
            out["y"] = y[ts] - y[ts - h]
        else:
            out["y_h"], out["y_h1"], out["y_12"] = y[ts - h], y[ts - h - 1], y[ts - 12]
            out["y"] = y[ts]
        return out
    return frame(np.arange(12 + h, o)), frame([o + h - 1])


def _kumo_path(df, o, H, a, seed, target):
    cols = CHANGE_COLS if target == "change" else LEVEL_COLS
    add = float(df["y"].iloc[o - 1]) if target == "change" else 0.0
    med, lo, hi = np.empty(H), np.empty(H), np.empty(H)
    for h in range(1, H + 1):
        ctx, qry = _horizon_frames(df, o, h, target)
        xc, yc, xq = C.tables_one_frame(ctx, qry, cols, "y", SERIES_OV)     # the query's target is blanked
        q = C.regress(xc, yc, xq, size=a["size"], num_estimators=a["num_estimators"], seed=seed)
        med[h - 1], lo[h - 1], hi[h - 1] = (add + float(q[c].iloc[0]) for c in ("q500", "q100", "q900"))
    return med, lo, hi


def _ridge_path(df, o, H):
    def design(d):
        m = pd.get_dummies(d["month"].astype(int), prefix="m", dtype=float).reindex(
            columns=[f"m_{k}" for k in range(1, 13)], fill_value=0.0)
        return pd.concat([m.reset_index(drop=True), d[CHANGE_COLS[1:]].reset_index(drop=True).astype(float)], axis=1)
    last, out = float(df["y"].iloc[o - 1]), np.empty(H)
    for h in range(1, H + 1):
        ctx, qry = _horizon_frames(df, o, h, "change")
        Xc, Xq = design(ctx), design(qry)
        mu, sd = Xc.mean(), Xc.std().replace(0, 1.0)
        mdl = Ridge(alpha=1e-3).fit((Xc - mu) / sd, ctx["y"].to_numpy(float))
        out[h - 1] = last + float(mdl.predict((Xq - mu) / sd)[0])
    return out


def _chronos(df, o, H, cov):
    import forecast as F
    y = df["y"].to_numpy(float)
    if cov:
        X = df[["x1", "x2"]].reset_index(drop=True)
        bands = F.chronos2(y[:o], x_hist=X.iloc[:o], x_future=X.iloc[o:o + H], device=C.DEVICE)
    else:
        bands = F.chronos2(y[:o], horizon=H, device=C.DEVICE)
    col = lambda end: bands[[c for c in bands.columns if str(c).endswith(end)][0]].to_numpy(float)  # noqa: E731
    return np.asarray(F.median(bands), float), col("q10"), col("q90")


def k7_43(spec, cell, opts):
    """One monthly series, 5 yearly origins, 12 steps: Kumo Tabular on change and on level columns, a ridge on
    the change columns, Chronos-2 with and without the drivers' future paths, seasonal naive and ETS."""
    from statsmodels.tsa.holtwinters import ExponentialSmoothing
    seed, g = cell["seed"], spec["generator"]
    df, _ = GEN.make_driver_series(n_months=g["n_months"], seed=seed, shape=g["shape"])
    y = df["y"].to_numpy(float)
    H, origins = int(g["horizon"]), [int(o) for o in g["origins"]]
    scale = {o: float(np.mean(np.abs(y[12:o] - y[:o - 12]))) for o in origins}

    def score(m, path):
        errs, cover = [], []
        for o in origins:
            res = path(o)
            med = res[0] if isinstance(res, tuple) else res
            actual = y[o:o + H]
            errs.append(float(np.mean(np.abs(np.asarray(med, float) - actual))) / scale[o])
            if isinstance(res, tuple):
                cover.append(float(np.mean((actual >= res[1]) & (actual <= res[2]))))
        m["mase"] = float(np.mean(errs))
        m["mase_by_origin"] = [round(e, 6) for e in errs]
        if cover:
            m["coverage_80"] = float(np.mean(cover))

    def ets(o):
        return ExponentialSmoothing(y[:o], trend="add", seasonal="add", seasonal_periods=12).fit().forecast(H)

    paths = {"kumo_diff": lambda a: lambda o: _kumo_path(df, o, H, a, seed, "change"),
             "kumo_level": lambda a: lambda o: _kumo_path(df, o, H, a, seed, "level"),
             "ridge_diff": lambda a: lambda o: _ridge_path(df, o, H),
             "chronos2_cov": lambda a: lambda o: _chronos(df, o, H, True),
             "chronos2_none": lambda a: lambda o: _chronos(df, o, H, False),
             "seasonal_naive": lambda a: lambda o: y[o - 12:o - 12 + H],
             "ets": lambda a: ets}
    arms = {}
    for name in spec["arms"]:
        a = arm_cfg(spec, name, opts)

        def f(m, a=a, name=name):
            with C.timed(m):
                score(m, paths[name](a))
        arms[name] = run_arm(a, f)
    return {"data_sha": kb.data_sha(df), "arms": arms,
            "baseline": {k: arms[k]["metrics"].get("mase") for k in ("seasonal_naive", "ets")}}


REGISTRY = {"K1-41": k7_41, "K1-42": k7_42, "K1-43": k7_43, "K1-44": k7_43}
