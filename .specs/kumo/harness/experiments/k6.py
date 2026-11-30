"""Round-6 experiments (the round-5 deferred list in GRILL-r5.md): per-line panel baselines, Kumo Relational
settings, duplicate rows of any kind, the classification claims at the wrapper defaults, a structural break,
model size on more seeds, the sign_check placebo band and signed gradient attributions.
Same return shape as k1.py: {"data_sha", "arms": {arm: run_arm(...)}, "baseline"}.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import Ridge

HARNESS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HARNESS))
sys.path.insert(0, str(HARNESS.parents[2] / "skills" / "kumo" / "tools"))
import baselines as B  # noqa: E402
import generators as GEN  # noqa: E402
import kb  # noqa: E402
from experiments import common as C  # noqa: E402
from experiments.k1 import (PANEL_OV, TEST_ANCHOR, TRAIN_ANCHORS, arm_cfg, fixed, k1_08, kumo_panel,  # noqa: E402
                            panel, relational_sample, run_arm, vendor_classify, vendors)

DRIVERS = ["gdp_g", "gdp_g_lag1", "rate_10y", "equity_vol", "credit_spread", "y_lag4"]
VENDOR_CATS = {"tier": "categorical", "category": "categorical", "country": "categorical", "y": "categorical"}


# ---------------------------------------------------------------- panel baselines (K1-30)
def _h_masks(qry):
    """First 4 test quarters (y_lag4 comes from the context: known at the forecast origin) and the rest
    (y_lag4 inside the test block: teacher forcing)."""
    qs = np.sort(qry["quarter_end"].unique())
    h4 = qry["quarter_end"].isin(qs[:4]).to_numpy()
    return h4, ~h4


def _point_scores(pred, qry, m):
    y = qry["y"].to_numpy(float)
    p = np.asarray(pred, float)
    h4, rest = _h_masks(qry)
    m["rmse_y"] = C.rmse(p, y)
    m["rmse_h4"] = C.rmse(p[h4], y[h4])
    m["rmse_h5_16"] = C.rmse(p[rest], y[rest])


def ridge_pooled(ctx, qry, kink=False):
    """B.panel_baselines' ridge (line and quarter dummies, common slopes), returning predictions."""
    Xc, Xq = B.panel_design(ctx, kink), B.panel_design(qry, kink)
    Xq = Xq.reindex(columns=Xc.columns, fill_value=0.0)
    mu, sd = Xc.mean(), Xc.std().replace(0, 1.0)
    mdl = Ridge(alpha=1e-3).fit((Xc - mu) / sd, ctx["y"])
    return mdl.predict((Xq - mu) / sd)


def _line_design(df, kink):
    q = pd.get_dummies(df["qtr"].astype(int), prefix="q", dtype=float).reindex(
        columns=[f"q_{k}" for k in (1, 2, 3, 4)], fill_value=0.0)
    x = pd.concat([q.reset_index(drop=True), df[DRIVERS].reset_index(drop=True).astype(float)], axis=1)
    if kink:
        x["vol_kink"] = np.maximum(df["equity_vol"].to_numpy(float) - GEN.VOL_KINK, 0.0)
    return x


def ridge_per_line(ctx, qry, kink=False):
    """One ridge per line: its own intercept, quarter effects and slopes (the generator's form, without the
    kink unless kink=True)."""
    pred = np.full(len(qry), np.nan)
    for line, cg in ctx.groupby("line"):
        qi = (qry["line"] == line).to_numpy()
        if not qi.any():
            continue
        Xc, Xq = _line_design(cg, kink), _line_design(qry[qi], kink)
        mu, sd = Xc.mean(), Xc.std().replace(0, 1.0)
        mdl = Ridge(alpha=1e-3).fit((Xc - mu) / sd, cg["y"].to_numpy(float))
        pred[qi] = mdl.predict((Xq - mu) / sd)
    return pred


def gbm_pooled(ctx, qry, seed):
    def X(df):
        x = df[DRIVERS].astype(float).reset_index(drop=True)
        x["line"] = df["line"].str[1:].astype(int).to_numpy()
        x["qtr"] = df["qtr"].astype(int).to_numpy()
        return x
    mdl = HistGradientBoostingRegressor(max_iter=300, learning_rate=0.05, categorical_features=[6, 7],
                                        random_state=seed).fit(X(ctx), ctx["y"].to_numpy(float))
    return mdl.predict(X(qry))


def k6_30(spec, cell, opts):
    seed = cell["seed"]
    hist, truth, ctx, qry, is_test = panel(spec, seed)
    y = qry["y"].to_numpy(float)
    arms = {}
    for name in ("kumo", "kumo_default"):
        a = arm_cfg(spec, name, opts)

        def f(m, a=a):
            with C.timed(m):
                q = kumo_panel(ctx, qry, a, seed)
            _point_scores(q[a["point"]], qry, m)
            c90 = float(np.mean((q["q050"] <= y) & (y <= q["q950"])))
            c50 = float(np.mean((q["q250"] <= y) & (y <= q["q750"])))
            m.update(coverage_90=c90, coverage_50=c50, coverage_90_abs_err=abs(c90 - 0.9),
                     coverage_50_abs_err=abs(c50 - 0.5))

        arms[name] = run_arm(a, f)
    preds = {"ridge_linear": ridge_pooled(ctx, qry), "ridge_with_kink": ridge_pooled(ctx, qry, kink=True),
             "ridge_per_line": ridge_per_line(ctx, qry), "ridge_per_line_kink": ridge_per_line(ctx, qry, kink=True),
             "gbm": gbm_pooled(ctx, qry, seed), "oracle": truth["y_mean"][is_test]}
    for name, p in preds.items():
        m = {}
        _point_scores(p, qry, m)
        arms[name] = fixed(spec["arms"][name], m)
    base = {n: arms[n]["metrics"]["rmse_y"] for n in preds}
    return {"data_sha": kb.data_sha(ctx[GEN.FEATS + ["y"]]), "arms": arms, "baseline": base}


# ---------------------------------------------------------------- Kumo Relational settings (K1-32)
def relational_forward_n(sc, sq, seed, num_estimators):
    """KumoRelational on C.DEVICE with num_estimators (k1.relational_forward fixes it at 1)."""
    import torch
    model = C.model("KumoRelational", task="classification")
    dev = C.DEVICE
    ctx_t, qry_t = sc.task_table.to(dev), sq.task_table.to(dev)
    with torch.no_grad():
        out = model(x_context=ctx_t.drop_columns("y"), y_context=ctx_t[:, "y"], x_query=qry_t.drop_columns("y"),
                    related_context_tables=sc.related_tables.to(dev),
                    related_query_tables=sq.related_tables.to(dev), num_estimators=int(num_estimators),
                    generator=C.gen(seed))
    return out.to_arrow().to_pandas()["1"].to_numpy()


def k6_32(spec, cell, opts):
    seed = cell["seed"]
    tabs = vendors(spec, seed)
    anchors = TRAIN_ANCHORS[-3:]          # K1-15's rows: up to 10,000 context examples
    tr, te = B.vendor_frame(tabs, anchors), B.vendor_frame(tabs, [TEST_ANCHOR])
    yt = te["y"].to_numpy()
    arms, slot = {}, {}
    rel = sorted([n for n, a in spec["arms"].items() if a.get("model") == "KumoRelational"],
                 key=lambda n: spec["arms"][n]["num_neighbors"])          # one sample per neighbour count
    for name in rel:
        a = dict(spec["arms"][name])

        def f(m, a=a):
            k = int(a["num_neighbors"])
            if slot.get("k") != k:
                slot.clear()
                with C.timed(m, "sample_seconds"):
                    slot["k"], slot["s"] = k, relational_sample(tabs, tr, te, num_neighbors=(k,))
            sc, sq = slot["s"]
            with C.timed(m):
                p = relational_forward_n(sc, sq, seed, a["num_estimators"])
            m.update(B.binary_scores(yt, p), n_context=len(tr), peak_rss_gb=round(C.peak_rss_gb(), 3))

        arms[name] = run_arm(a, f)
    slot.clear()
    for name in [n for n, a in spec["arms"].items() if a.get("model") == "KumoTabular"]:
        a = arm_cfg(spec, name, opts)

        def g(m, a=a):
            with C.timed(m):
                p = vendor_classify(tr, te, a, seed)
            m.update(B.binary_scores(yt, p), n_context=len(tr))

        arms[name] = run_arm(a, g)
    gbm = B.vendor_gbm_baseline(tabs, anchors, TEST_ANCHOR, leak=False, seed=seed)
    arms["gbm"] = fixed(spec["arms"]["gbm"], gbm)
    return {"data_sha": kb.data_sha(tr), "arms": arms, "baseline": {"gbm_same_rows": gbm}}


# ---------------------------------------------------------------- vendors at the wrapper defaults (K1-33, K1-34)
def vendor_classify_cat(tr, te, a, seed, drop=("vendor_id", "anchor")):
    """As k1.vendor_classify, but the integer codes of tier, category and country are declared categorical,
    as examples/classification.py does before T.classify."""
    cols = [c for c in tr.columns if c not in drop]
    both = pd.concat([tr[cols], te[cols]], ignore_index=True)
    both["y"] = both["y"].astype(int)
    feats = [c for c in cols if c != "y"]
    ov = {k: v for k, v in VENDOR_CATS.items() if k in both.columns}
    xc, yc, xq = C.tables_one_frame(both.iloc[:len(tr)], both.iloc[len(tr):], feats, "y", ov)
    return C.classify(xc, yc, xq, size=a["size"], num_estimators=a["num_estimators"], seed=seed)


def _cls_metrics(yt, p, c, m):
    y = yt.astype(float)
    m.update(B.binary_scores(yt, p), brier=float(np.mean((p - y) ** 2)), mean_pred=float(np.mean(p)),
             n_context=int(len(c)), n_unique_rows=int(len(c.drop_duplicates())),
             context_positive_share=float(c["y"].mean()))


def k6_33(spec, cell, opts):
    seed = cell["seed"]
    tabs = vendors(spec, seed)
    ctx = B.vendor_frame(tabs, TRAIN_ANCHORS[:-1])
    te = B.vendor_frame(tabs, [TEST_ANCHOR])
    yt = te["y"].to_numpy()
    rng = np.random.default_rng(seed)
    n = len(ctx)
    half = ctx.iloc[np.sort(rng.choice(n, n // 2, replace=False))]
    dup = ctx.iloc[np.sort(rng.choice(n, int(round(spec["arms"]["dup20"]["duplicated_share"] * n)), replace=False))]
    frames = {"natural": ctx, "dup20": pd.concat([ctx, dup], ignore_index=True), "half": half,
              "half_dup": pd.concat([half, half], ignore_index=True)}
    arms = {}
    for name in spec["arms"]:
        a = arm_cfg(spec, name, opts)
        c = frames[name].sample(frac=1.0, random_state=seed).reset_index(drop=True)

        def f(m, a=a, c=c):
            with C.timed(m):
                p = vendor_classify_cat(c, te, a, seed)
            _cls_metrics(yt, p, c, m)

        arms[name] = run_arm(a, f)
    return {"data_sha": kb.data_sha(ctx), "arms": arms, "baseline": None}


def k6_34(spec, cell, opts):
    """K1-10 and K1-12 at the wrapper defaults: size large, 1 estimator, integer codes declared categorical."""
    seed = cell["seed"]
    tabs = vendors(spec, seed)
    arms = {}
    # K1-10: all six train anchors, against gradient boosting on the same rows
    gbm = B.vendor_gbm_baseline(tabs, TRAIN_ANCHORS, TEST_ANCHOR, leak=False, seed=seed)
    tr, te = B.vendor_frame(tabs, TRAIN_ANCHORS), B.vendor_frame(tabs, [TEST_ANCHOR])
    a = arm_cfg(spec, "kumo", opts)

    def kumo(m):
        with C.timed(m):
            p = vendor_classify_cat(tr, te, a, seed)
        m.update(B.binary_scores(te["y"].to_numpy(), p), n_context=len(tr), n_query=len(te))

    arms["kumo"] = run_arm(a, kumo)
    arms["gbm"] = fixed(spec["arms"]["gbm"], gbm)
    # K1-12: five anchors in the context, the sixth held out for isotonic recalibration
    ctx = B.vendor_frame(tabs, TRAIN_ANCHORS[:-1])
    cal = B.vendor_frame(tabs, [TRAIN_ANCHORS[-1]])
    pos, neg = ctx[ctx["y"]], ctx[~ctx["y"]]
    for name in ("natural", "oversampled", "undersampled"):
        a = arm_cfg(spec, name, opts)
        c = ctx
        if name == "oversampled":
            need = int(round(a["positive_share"] * len(neg) / (1 - a["positive_share"])))
            c = pd.concat([neg, pos.sample(need, replace=True, random_state=seed)], ignore_index=True)
        elif name == "undersampled":
            keep = int(round(len(pos) * (1 - a["positive_share"]) / a["positive_share"]))
            c = pd.concat([pos, neg.sample(keep, replace=False, random_state=seed)], ignore_index=True)
        c = c.sample(frac=1.0, random_state=seed).reset_index(drop=True)

        def f(m, a=a, c=c):
            q = pd.concat([cal, te], ignore_index=True)
            with C.timed(m):
                p = vendor_classify_cat(c, q, a, seed)
            p_cal, p_te = p[:len(cal)], p[len(cal):]
            y_te, y_cal = te["y"].to_numpy().astype(float), cal["y"].to_numpy().astype(float)
            iso = IsotonicRegression(out_of_bounds="clip").fit(p_cal, y_cal)
            m.update(B.binary_scores(te["y"].to_numpy(), p_te), context_positive_share=float(c["y"].mean()),
                     mean_pred=float(p_te.mean()), brier=float(np.mean((p_te - y_te) ** 2)),
                     brier_isotonic=float(np.mean((iso.predict(p_te) - y_te) ** 2)))

        arms[name] = run_arm(a, f)
    return {"data_sha": kb.data_sha(tr), "arms": arms, "baseline": {"gbm": gbm}}


# ---------------------------------------------------------------- a structural break (K1-36)
def _report_curve(ctx, a, seed):
    """The report's context-size curve alone: Fit at the wrapper defaults, the report's time-ordered folds and
    curve (budget normal, importance off). -> curve dict"""
    import report as R
    import tabular as T
    f = T.fit(ctx, GEN.FEATS, "y", task="regression", overrides=PANEL_OV, size=a["size"],
              num_estimators=a["num_estimators"], seed=seed, device=C.DEVICE)
    o = dict(R.BUDGETS["normal"])
    o["imp_folds"] = 0
    S = R._Tab(f, o, None, None, ctx["quarter_end"].to_numpy(), None, None, seed)
    R._cv(S)
    out = R._curve(S)
    f.release()
    return out


def k6_36(spec, cell, opts):
    seed = cell["seed"]
    g = spec["generator"]
    arms = {}
    shas = {}
    for regime in ("break", "stable"):
        if regime == "break":
            hist, _ = GEN.make_macro_panel_break(n_lines=g["n_lines"], n_q=g["n_q"], seed=seed,
                                                 break_from_end=g["break_from_end"],
                                                 slope_factor=g["slope_factor"], level_shift=g["level_shift"])
        else:
            hist, _ = GEN.make_macro_panel(n_lines=g["n_lines"], n_q=g["n_q"], seed=seed)
        ctx, qry, _ = GEN.split_panel(hist, n_test_q=g["n_test_q"])
        shas[regime] = kb.data_sha(ctx[GEN.FEATS + ["y"]])
        quarters = np.sort(ctx["quarter_end"].unique())
        for name, a0 in spec["arms"].items():
            if a0["regime"] != regime:
                continue
            a = arm_cfg(spec, name, opts)
            if a.get("model") == "report_curve":
                def f(m, a=a, ctx=ctx):
                    with C.timed(m):
                        cv = _report_curve(ctx, a, seed)
                    summ = [s for s in cv["summary"] if s["Kumo"] is not None]
                    best = min(summ, key=lambda s: s["Kumo"]) if not cv["higher_better"] else max(summ, key=lambda s: s["Kumo"])
                    full = [s for s in summ if s["fraction"] == 1.0][0]["Kumo"]
                    m.update(curve_best_fraction=best["fraction"], curve_prefers_recent=bool(best["fraction"] < 1.0),
                             curve_full_mae=full, curve=[{k: s[k] for k in ("fraction", "rows", "Kumo")} for s in summ],
                             gain_full_mean=cv["gain_full"]["mean"], gain_full_se=cv["gain_full"]["se"], how=cv["how"])
            else:
                k = a["context_quarters"]
                sub = ctx[ctx["quarter_end"] >= quarters[-k]] if k < len(quarters) else ctx

                def f(m, a=a, sub=sub, qry=qry):
                    with C.timed(m):
                        q = kumo_panel(sub, qry, a, seed)
                    m["rmse_y"] = C.rmse(q["q500"], qry["y"])
                    m["context_rows"] = len(sub)
            arms[name] = run_arm(a, f)
    return {"data_sha": shas["break"], "arms": arms, "baseline": {"stable_data_sha": shas["stable"]}}


# ---------------------------------------------------------------- the sign_check placebo band (K1-31)
def _shock(ctx, qry, driver, sd_mult):
    """+sd_mult SD of the context column, or minus it when that leaves fewer shocked rows past the range."""
    sd, lo, hi = float(ctx[driver].std()), float(ctx[driver].min()), float(ctx[driver].max())
    up = float(np.mean(qry[driver] + sd_mult * sd > hi))
    dn = float(np.mean(qry[driver] - sd_mult * sd < lo))
    return (sd_mult * sd, up) if up <= dn else (-sd_mult * sd, dn)


def _both_signs(res):
    """The check's verdict for an expected +1 and -1 response from one set of forward passes."""
    md, nulls, alpha = res["mean_delta"], res["placebo_deltas"], res["alpha"]
    share_pos = res["share"] if res["expected_sign"] == 1 else 1.0 - res["share"]
    out = {}
    for s in (+1, -1):
        naive = bool(np.sign(md) == s)
        p = (1 + sum(1 for d in nulls if s * d >= s * md)) / (len(nulls) + 1)
        share = share_pos if s == 1 else 1.0 - share_pos
        group = bool(share >= res["min_share"])
        out[s] = {"naive": naive, "placebo": naive and p <= alpha, "naive_group": group,
                  "placebo_group": group and p <= alpha, "p": p}
    return out


def k6_31(spec, cell, opts):
    import tabular as T
    seed = cell["seed"]
    hist, truth, ctx, qry, is_test = panel(spec, seed)
    a0 = spec["arms"]["true_driver"]
    kw = dict(size=a0["size"], num_estimators=a0["num_estimators"], seed=seed, device=C.DEVICE,
              allow={"feature_range": "K1-31 measures the placebo test; the range guard has K1-23"})

    def run(driver, true_sign):
        shock, outside = _shock(ctx, qry, driver, a0["shock_sd"])
        expected = int(np.sign(shock)) * (true_sign or 1)
        res = T.sign_check(ctx, qry, GEN.FEATS, "y", driver, shock, expected, overrides=PANEL_OV, group="line",
                           min_share=a0["min_share"], placebo=a0["placebo"], alpha=a0["alpha"],
                           time=a0.get("placebo_time"), **kw)               # K1-39: circular time shifts
        res["min_share"] = a0["min_share"]
        return res, shock, outside, expected

    def true_arm(m):
        with C.timed(m):
            res, shock, outside, expected = run(a0["driver"], +1)
        v = _both_signs(res)[expected]
        m.update(pass_naive=v["naive"], pass_placebo=v["placebo"], pass_naive_group=v["naive_group"],
                 pass_placebo_group=v["placebo_group"], p_placebo=v["p"], mean_delta=res["mean_delta"],
                 placebo_band=res["placebo_band"], share_group=res["share"], shock=shock,
                 shocked_outside_share=outside)

    def null_arm(m):
        rows = []
        with C.timed(m):
            for d in spec["arms"]["null_drivers"]["drivers"]:
                res, shock, outside, _ = run(d, 0)
                for s, v in _both_signs(res).items():
                    rows.append(v)
                m[f"{d}_p_up"], m[f"{d}_p_down"] = _both_signs(res)[1]["p"], _both_signs(res)[-1]["p"]
                m[f"{d}_mean_delta"], m[f"{d}_shocked_outside_share"] = res["mean_delta"], outside
        for k in ("naive", "placebo", "naive_group", "placebo_group"):
            m[f"false_pass_{k}"] = float(np.mean([r[k] for r in rows]))
        m["tests"] = len(rows)

    arms = {"true_driver": run_arm(dict(a0), true_arm),
            "null_drivers": run_arm(dict(spec["arms"]["null_drivers"]), null_arm)}
    return {"data_sha": kb.data_sha(ctx[GEN.FEATS + ["y"]]), "arms": arms, "baseline": None}


# ---------------------------------------------------------------- signed gradient attributions (K1-38)
def _fd(fit, rows, col, sd, rel=0.05):
    """Central finite difference of the median with respect to one raw column (eps = rel SD)."""
    eps = rel * sd
    up = fit.predict(rows.assign(**{col: rows[col] + eps}), check=False)["q500"].to_numpy()
    dn = fit.predict(rows.assign(**{col: rows[col] - eps}), check=False)["q500"].to_numpy()
    return (up - dn) / (2 * eps)


def k6_38(spec, cell, opts):
    import tabular as T
    seed = cell["seed"]
    noise = [f"noise_{i}" for i in range(1, spec["generator"]["noise_columns"] + 1)]

    def add_noise(hist, truth, rng):
        for c in noise:
            hist[c] = rng.normal(0, 1, len(hist))

    hist, truth, ctx, qry, is_test = panel(spec, seed, add_noise)
    a = dict(spec["arms"]["kumo"])
    feats = GEN.FEATS + noise
    rows = qry.iloc[:a["query_rows"]].reset_index(drop=True)
    cols = DRIVERS + noise
    positive = ["gdp_g", "gdp_g_lag1", "y_lag4"]           # positive slope in every line by construction

    def f(m):
        with C.timed(m):
            fit = T.fit(ctx, feats, "y", task="regression", overrides=PANEL_OV, size=a["size"], num_estimators=1,
                        seed=seed, device=C.DEVICE)
            g = T.gradients(fit, rows)
        signs, scale = T._recipe_numeric(fit)
        raw = {c: g[c].to_numpy() * signs[c] * scale[c] for c in cols}          # the explainer's own numbers
        fd = {c: _fd(fit, rows, c, float(ctx[c].std())) for c in cols}
        fit.release()
        big_cut = 0.1 * max(abs(float(fd[c].mean())) for c in cols)
        big = [c for c in cols if abs(float(fd[c].mean())) > big_cut]
        agree = lambda src, cs: float(np.mean([np.sign(np.mean(src[c])) == np.sign(fd[c].mean()) for c in cs]))  # noqa: E731
        corr = {c: float(np.corrcoef(g[c].to_numpy(), fd[c])[0, 1]) for c in cols}
        flipped = [c for c in big if signs[c] < 0]
        imp = {c: float(np.mean(np.abs(g[c].to_numpy() * float(ctx[c].std())))) for c in cols}
        order = sorted(imp, key=imp.get, reverse=True)
        m.update(corrected_fd_sign_agree=agree({c: g[c].to_numpy() for c in cols}, cols),
                 corrected_fd_sign_agree_big=agree({c: g[c].to_numpy() for c in cols}, big),
                 raw_fd_sign_agree=agree(raw, cols), raw_fd_sign_agree_big=agree(raw, big),
                 raw_wrong_when_flipped=(None if not flipped else 1.0 - agree(raw, flipped)),
                 flipped=[c for c in cols if signs[c] < 0], big_columns=big, corr_gdp=corr["gdp_g"],
                 gdp_log_ratio_abs=(abs(float(np.log(g["gdp_g"].mean() / fd["gdp_g"].mean())))
                                    if g["gdp_g"].mean() * fd["gdp_g"].mean() > 0 else None),
                 corr_min_big=min(corr[c] for c in big), corrected_gdp_positive=bool(g["gdp_g"].mean() > 0),
                 raw_gdp_positive=bool(raw["gdp_g"].mean() > 0),
                 corrected_true_signs=float(np.mean([g[c].mean() > 0 for c in positive])),
                 raw_true_signs=float(np.mean([raw[c].mean() > 0 for c in positive])),
                 noise_below_gdp_g=bool(all(order.index(c) > order.index("gdp_g") for c in noise)),
                 gdp_g_rank=order.index("gdp_g") + 1, feature_order=order,
                 corrected_mean={c: float(g[c].mean()) for c in cols}, fd_mean={c: float(fd[c].mean()) for c in cols},
                 b_true_mean=float(np.mean(truth["b"])))

    return {"data_sha": kb.data_sha(ctx[feats + ["y"]]), "arms": {"kumo": run_arm(a, f)}, "baseline": None}


def k6_40(spec, cell, opts):
    """tabular.gradients against the local derivative (a central difference at 1e-3 SD) inside the range, and at
    rows with gdp_g pushed far past it, where the recipe log-compresses the input (round-6 cold review)."""
    import tabular as T
    seed = cell["seed"]
    noise = [f"noise_{i}" for i in range(1, spec["generator"]["noise_columns"] + 1)]

    def add_noise(hist, truth, rng):
        for c in noise:
            hist[c] = rng.normal(0, 1, len(hist))

    hist, truth, ctx, qry, is_test = panel(spec, seed, add_noise)
    a = dict(spec["arms"]["kumo"])
    feats = GEN.FEATS + noise
    cols = DRIVERS + noise
    rows = qry.iloc[:a["query_rows"]].reset_index(drop=True)
    far = rows.assign(gdp_g=float(ctx["gdp_g"].mean()) + a["far_sd"] * float(ctx["gdp_g"].std()))

    def f(m):
        with C.timed(m):
            fit = T.fit(ctx, feats, "y", task="regression", overrides=PANEL_OV, size=a["size"], num_estimators=1,
                        seed=seed, device=C.DEVICE)
            g = T.gradients(fit, pd.concat([rows, far], ignore_index=True))
        n = len(rows)
        g_in, g_far = g.iloc[:n], g.iloc[n:]
        sd = {c: float(ctx[c].std()) for c in cols}
        exact = {c: _fd(fit, rows, c, sd[c], rel=a["fd_exact"]) for c in cols}
        secant = {c: _fd(fit, rows, c, sd[c], rel=a["fd_secant"]) for c in cols}
        far_fd = _fd(fit, far, "gdp_g", sd["gdp_g"], rel=a["fd_exact"])
        fit.release()
        big = [c for c in cols if abs(exact[c].mean()) > 0.1 * max(abs(exact[x].mean()) for x in cols)]
        agree = lambda ref, cs: float(np.mean([np.sign(g_in[c].mean()) == np.sign(ref[c].mean()) for c in cs]))  # noqa: E731

        def logr(a_, b_):
            return abs(float(np.log(a_ / b_))) if a_ * b_ > 0 else 10.0     # opposite signs: far outside the bar

        m.update(exact_sign_agree_big=agree(exact, big), secant_sign_agree_big=agree(secant, big),
                 exact_log_ratio_max_big=max(logr(g_in[c].mean(), exact[c].mean()) for c in big),
                 far_log_ratio_gdp=logr(float(np.median(g_far["gdp_g"].to_numpy() / far_fd)), 1.0),
                 big_columns=big, gradient_mean={c: float(g_in[c].mean()) for c in cols},
                 exact_mean={c: float(exact[c].mean()) for c in cols}, secant_mean={c: float(secant[c].mean()) for c in cols},
                 far_gradient_gdp=float(g_far["gdp_g"].mean()), far_fd_gdp=float(far_fd.mean()))

    return {"data_sha": kb.data_sha(ctx[feats + ["y"]]), "arms": {"kumo": run_arm(a, f)}, "baseline": None}


REGISTRY = {"K1-30": k6_30, "K1-31": k6_31, "K1-38": k6_38, "K1-39": k6_31, "K1-40": k6_40, "K1-32": k6_32, "K1-33": k6_33, "K1-34": k6_34, "K1-36": k6_36,
            "K1-37": k1_08}   # K1-37: K1-08's protocol on 30 fresh seeds
