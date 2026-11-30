"""Phase 1: real weights, in process. Each function returns
{"data_sha", "arms": {arm: {"arm", "metrics", "warnings", "error"}}, "baseline"}.

opts: {"pass": "first"|"full"}. First pass uses size="small" for every arm whose size is not the
factor under test (size_fixed); the runner limits seeds.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HARNESS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HARNESS))
sys.path.insert(0, str(HARNESS.parents[2] / "skills" / "kumo" / "tools"))
import baselines as B  # noqa: E402
import generators as GEN  # noqa: E402
import guards  # noqa: E402
import kb  # noqa: E402
from experiments import common as C  # noqa: E402

PANEL_OV = {"line": "categorical", "qtr": "categorical"}
TRAIN_ANCHORS = pd.date_range("2024-07-01", "2025-10-01", freq="QS")
TEST_ANCHOR = pd.Timestamp("2026-04-01")


def arm_cfg(spec, name, opts):
    a = dict(spec["arms"][name])
    if "size" in a and not a.get("size_fixed") and opts["pass"] == "first":
        a["size"] = "small"
    return a


def run_arm(cfg, fn):
    res = {"arm": cfg, "metrics": {}, "warnings": [], "error": None}
    try:
        with C.caught(res["warnings"]):
            fn(res["metrics"])
    except Exception as error:  # a failed call is recorded and scored as a loss
        res["error"] = f"{type(error).__name__}: {str(error)[:900]}"
    return res


def fixed(cfg, metrics):
    return {"arm": cfg, "metrics": metrics, "warnings": [], "error": None}


def panel(spec, seed, extra=None):
    g = spec["generator"]
    hist, truth = GEN.make_macro_panel(n_lines=g["n_lines"], n_q=g["n_q"], seed=seed)
    if extra:
        extra(hist, truth, np.random.default_rng(1000 + seed))
    ctx, qry, is_test = GEN.split_panel(hist, n_test_q=g["n_test_q"])
    return hist, truth, ctx, qry, is_test


def kumo_panel(ctx, qry, a, seed, feats=None, target="y", one_frame=True):
    feats = feats or GEN.FEATS
    enc = C.tables_one_frame if one_frame else C.tables_two_frames
    xc, yc, xq = enc(ctx, qry, feats, target, PANEL_OV)
    return C.regress(xc, yc, xq, size=a["size"], num_estimators=a["num_estimators"], seed=seed)


def score_panel(m, q, y, point="q500"):
    y = np.asarray(y, float)
    m["rmse_y"] = C.rmse(q[point], y)
    m["coverage_90"] = float(np.mean((q["q050"] <= y) & (y <= q["q950"])))
    m["coverage_50"] = float(np.mean((q["q250"] <= y) & (y <= q["q750"])))
    m["peak_rss_gb"] = round(C.peak_rss_gb(), 3)


def panel_baseline(ctx, qry, truth, is_test):
    return B.panel_baselines(ctx, qry, truth["y_mean"][is_test])


# ---------------------------------------------------------------- K1-00 install smoke
def k1_00(spec, cell, opts):
    import sdm
    from sdm.evaluation import to_class_indices
    from sklearn.datasets import load_breast_cancer, load_diabetes
    arms = {}

    def bc(m):
        df = C.for_device(load_breast_cancer(as_frame=True).frame)
        t = sdm.TableTensor.from_pandas(df=df, stypes=sdm.infer_stypes(df, overrides={"target": "categorical"}),
                                        device=C.DEVICE)
        ctx, qry = t[:300], t[300:]
        model = C.model("KumoTabular", task="classification", size="small")
        with C.timed(m):
            probs = model(x_context=ctx.drop_columns("target"), y_context=ctx["target"],
                          x_query=qry.drop_columns("target"), num_estimators=8, generator=C.gen(0))
        scores, labels = to_class_indices(probs, qry["target"])
        m.update(accuracy=float((scores.argmax(dim=-1) == labels).float().mean()), nvidia_accuracy=0.974,
                 query_rows=int(labels.shape[0]), used_to_class_indices=True)

    def diab(m):
        df = C.for_device(load_diabetes(as_frame=True).frame)
        t = sdm.TableTensor.from_pandas(df, stypes=sdm.infer_stypes(df), device=C.DEVICE)
        ctx, qry = t[:300], t[300:]
        model = C.model("KumoTabular", task="regression", size="small")
        with C.timed(m):
            q = model(x_context=ctx.drop_columns("target"), y_context=ctx["target"],
                      x_query=qry.drop_columns("target"), generator=C.gen(0))
        med = q["q500"].numerical.squeeze(-1).float().cpu()
        y = qry["target"].numerical.squeeze(-1).float().cpu()
        m.update(mae=float((med - y).abs().mean()), nvidia_mae=41.23, query_rows=int(med.shape[0]))

    arms["breast_cancer"] = run_arm(spec["arms"]["breast_cancer"], bc)
    arms["diabetes"] = run_arm(spec["arms"]["diabetes"], diab)
    s = spec["arms"]["summary"]
    acc = arms["breast_cancer"]["metrics"].get("accuracy")
    mae = arms["diabetes"]["metrics"].get("mae")
    ok = acc is not None and mae is not None and acc >= s["accuracy_min"] and abs(mae / 41.23 - 1) <= s["mae_rel_tol"]
    arms["summary"] = fixed(s, {"smoke_pass": bool(ok), "accuracy": acc, "mae": mae,
                                "mae_rel_diff": None if mae is None else round(mae / 41.23 - 1, 4)})
    return {"data_sha": None, "arms": arms, "baseline": {"nvidia_accuracy": 0.974, "nvidia_mae": 41.23}}


# ---------------------------------------------------------------- panel experiments
def k1_01(spec, cell, opts):
    seed = cell["seed"]
    hist, truth, ctx, qry, is_test = panel(spec, seed)
    pb = panel_baseline(ctx, qry, truth, is_test)
    a = arm_cfg(spec, "kumo", opts)

    def kumo(m):
        with C.timed(m):
            q = kumo_panel(ctx, qry, a, seed)
        score_panel(m, q, qry["y"], a["point"])

    arms = {"kumo": run_arm(a, kumo)}
    for b in ("ridge_linear", "ridge_with_kink", "oracle"):
        arms[b] = fixed(spec["arms"][b], {"rmse_y": pb[b]})
    return {"data_sha": kb.data_sha(ctx[GEN.FEATS + ["y"]]), "arms": arms, "baseline": pb}


def k1_02(spec, cell, opts):
    seed = cell["seed"]

    def add_level(hist, truth, rng):
        hist["lrev"] = np.log(hist["revenue"])
        hist["lrev_lag1"] = hist.groupby("line")["lrev"].shift(1)

    hist, truth, ctx, qry, is_test = panel(spec, seed, add_level)
    pb = panel_baseline(ctx, qry, truth, is_test)
    ag, al = arm_cfg(spec, "growth", opts), arm_cfg(spec, "level", opts)

    def growth(m):
        with C.timed(m):
            q = kumo_panel(ctx, qry, ag, seed)
        m["rmse_y"] = C.rmse(q["q500"], qry["y"])

    def level(m):
        feats = GEN.FEATS + ["lrev_lag1"]
        g = guards.level_target(ctx["lrev"], qry["lrev"])
        m["guard_fired"] = not g["ok"]
        m["level_outside_context_share"] = float(np.mean((qry["lrev"] < ctx["lrev"].min()) |
                                                         (qry["lrev"] > ctx["lrev"].max())))
        with C.timed(m):
            q = kumo_panel(ctx, qry, al, seed, feats=feats, target="lrev")
        growth_hat = q["q500"].to_numpy() - qry["lrev_lag1"].to_numpy()
        m["rmse_y"] = C.rmse(growth_hat, qry["y"])
        m["rmse_level"] = C.rmse(q["q500"], qry["lrev"])

    return {"data_sha": kb.data_sha(ctx[GEN.FEATS + ["y"]]),
            "arms": {"growth": run_arm(ag, growth), "level": run_arm(al, level)}, "baseline": pb}


def k1_03(spec, cell, opts):
    seed = cell["seed"]
    hist, truth, ctx, qry, is_test = panel(spec, seed)
    pb = panel_baseline(ctx, qry, truth, is_test)
    ap, asp = arm_cfg(spec, "pooled", opts), arm_cfg(spec, "split", opts)

    def pooled(m):
        with C.timed(m):
            q = kumo_panel(ctx, qry, ap, seed)
        m["rmse_y"] = C.rmse(q["q500"], qry["y"])

    def split(m):
        feats = [f for f in GEN.FEATS if f != "line"]
        pred = np.full(len(qry), np.nan)
        with C.timed(m):
            for line in qry["line"].unique():
                ci, qi = ctx["line"] == line, (qry["line"] == line).to_numpy()
                xc, yc, xq = C.tables_one_frame(ctx[ci], qry[qi], feats, "y", {"qtr": "categorical"})
                pred[qi] = C.regress(xc, yc, xq, size=asp["size"], num_estimators=asp["num_estimators"],
                                     seed=seed)["q500"].to_numpy()
        m["rmse_y"] = C.rmse(pred, qry["y"])

    return {"data_sha": kb.data_sha(ctx[GEN.FEATS + ["y"]]),
            "arms": {"pooled": run_arm(ap, pooled), "split": run_arm(asp, split)}, "baseline": pb}


def k1_04(spec, cell, opts):
    seed = cell["seed"]
    hist, truth, ctx, qry, is_test = panel(spec, seed)
    a = arm_cfg(spec, "kumo", opts)
    lines = sorted(qry["line"].unique())
    b = dict(zip([f"L{i:02d}" for i in range(len(truth["b"]))], truth["b"]))
    d = dict(zip([f"L{i:02d}" for i in range(len(truth["d"]))], truth["d"]))

    def kumo(m):
        blocks = {"base": qry, "gdp_up": qry.assign(gdp_g=qry["gdp_g"] + 0.01),
                  "gdp_down": qry.assign(gdp_g=qry["gdp_g"] - 0.01),
                  "vol_20": qry.assign(equity_vol=0.20), "vol_40": qry.assign(equity_vol=0.40)}
        stacked = pd.concat(blocks.values(), ignore_index=True)
        with C.timed(m):
            q = kumo_panel(ctx, stacked, a, seed)["q500"].to_numpy()
        n = len(qry)
        out = {k: q[i * n:(i + 1) * n] for i, k in enumerate(blocks)}
        ln = qry["line"].to_numpy()
        mean_by_line = lambda v: pd.Series(v).groupby(ln).mean()
        d_up = mean_by_line(out["gdp_up"] - out["base"])
        d_dn = mean_by_line(out["gdp_down"] - out["base"])
        d_vol = mean_by_line(out["vol_40"] - out["vol_20"])
        signs = []
        for l in lines:
            signs += [np.sign(d_up[l]) == np.sign(b[l]), np.sign(d_dn[l]) == -np.sign(b[l]),
                      np.sign(d_vol[l]) == -1]
        b_hat = (d_up - d_dn) / 0.02
        d_hat = -d_vol / (0.40 - GEN.VOL_KINK)
        m.update(sign_share=float(np.mean(signs)),
                 sign_share_gdp=float(np.mean([np.sign(d_up[l]) == np.sign(b[l]) for l in lines])),
                 sign_share_vol=float(np.mean([d_vol[l] < 0 for l in lines])),
                 slope_rel_err_b=float(np.mean([abs(b_hat[l] - b[l]) / abs(b[l]) for l in lines])),
                 slope_rel_err_d=float(np.mean([abs(d_hat[l] - d[l]) / abs(d[l]) for l in lines])),
                 b_hat_mean=float(b_hat.mean()), b_true_mean=float(np.mean(list(b.values()))),
                 d_hat_mean=float(d_hat.mean()), d_true_mean=float(np.mean(list(d.values()))))

    return {"data_sha": kb.data_sha(ctx[GEN.FEATS + ["y"]]), "arms": {"kumo": run_arm(a, kumo)}, "baseline": None}


def k1_05(spec, cell, opts):
    seed = cell["seed"]

    def golden(hist, truth, rng):
        hist["golden"] = truth["y_mean"] + rng.normal(0, 0.002, len(hist))

    hist, truth, ctx, qry, is_test = panel(spec, seed, golden)
    pb = panel_baseline(ctx, qry, truth, is_test)
    ap, ag = arm_cfg(spec, "plain", opts), arm_cfg(spec, "golden", opts)
    res = {}

    def plain(m):
        with C.timed(m):
            q = kumo_panel(ctx, qry, ap, seed)
        m["rmse_y"] = C.rmse(q["q500"], qry["y"])
        m["gap_to_oracle"] = m["rmse_y"] - pb["oracle"]
        res["gap"] = m["gap_to_oracle"]

    def gold(m):
        with C.timed(m):
            q = kumo_panel(ctx, qry, ag, seed, feats=GEN.FEATS + ["golden"])
        m["rmse_y"] = C.rmse(q["q500"], qry["y"])
        m["gap_to_oracle"] = m["rmse_y"] - pb["oracle"]
        g0 = res.get("gap")
        m["gap_closed_share"] = None if not g0 or g0 <= 0 else float((g0 - m["gap_to_oracle"]) / g0)

    arms = {"plain": run_arm(ap, plain)}
    arms["golden"] = run_arm(ag, gold)
    return {"data_sha": kb.data_sha(ctx[GEN.FEATS + ["y"]]), "arms": arms, "baseline": pb}


def k1_06(spec, cell, opts):
    seed = cell["seed"]
    hist, truth, ctx, qry, is_test = panel(spec, seed)
    a = arm_cfg(spec, "kumo", opts)

    def kumo(m):
        with C.timed(m):
            q = kumo_panel(ctx, qry, a, seed)
        score_panel(m, q, qry["y"])
        m["coverage_90_abs_err"] = abs(m["coverage_90"] - 0.90)
        m["coverage_50_abs_err"] = abs(m["coverage_50"] - 0.50)
        m["pit_hist_10"] = np.histogram(C.pit(q, qry["y"]), bins=10, range=(0, 1))[0].tolist()

    return {"data_sha": kb.data_sha(ctx[GEN.FEATS + ["y"]]), "arms": {"kumo": run_arm(a, kumo)}, "baseline": None}


def k1_07(spec, cell, opts):
    seed = cell["seed"]
    hist, truth, ctx, qry, is_test = panel(spec, seed)
    pb = panel_baseline(ctx, qry, truth, is_test)
    xc, yc, xq = C.tables_one_frame(ctx, qry, GEN.FEATS, "y", PANEL_OV)
    arms = {}
    for name in spec["arms"]:
        a = arm_cfg(spec, name, opts)

        def f(m, a=a):
            with C.timed(m):
                q = C.regress(xc, yc, xq, size=a["size"], num_estimators=a["num_estimators"], seed=seed)
            m["rmse_y"] = C.rmse(q["q500"], qry["y"])

        arms[name] = run_arm(a, f)
    return {"data_sha": kb.data_sha(ctx[GEN.FEATS + ["y"]]), "arms": arms, "baseline": pb}


def k1_08(spec, cell, opts):
    seed = cell["seed"]
    hist, truth, ctx, qry, is_test = panel(spec, seed)
    pb = panel_baseline(ctx, qry, truth, is_test)
    xc, yc, xq = C.tables_one_frame(ctx, qry, GEN.FEATS, "y", PANEL_OV)
    arms = {}
    for name in ("small", "medium", "large"):
        a = arm_cfg(spec, name, opts)

        def f(m, a=a):
            with C.timed(m):
                q = C.regress(xc, yc, xq, size=a["size"], num_estimators=a["num_estimators"], seed=seed)
            m["rmse_y"] = C.rmse(q["q500"], qry["y"])
            m["process_peak_rss_gb"] = round(C.peak_rss_gb(), 3)   # cumulative: arms run small -> large
            mdl = C.model("KumoTabular", task="regression", size=a["size"])
            m["parameters"] = int(sum(p.numel() for p in mdl.parameters()))

        arms[name] = run_arm(a, f)
    return {"data_sha": kb.data_sha(ctx[GEN.FEATS + ["y"]]), "arms": arms, "baseline": pb}


def k1_09(spec, cell, opts):
    seed = cell["seed"]
    hist, truth, ctx, qry, is_test = panel(spec, seed)
    pb = panel_baseline(ctx, qry, truth, is_test)
    quarters = np.sort(ctx["quarter_end"].unique())
    arms = {}
    for name in spec["arms"]:
        a = arm_cfg(spec, name, opts)
        k = a["context_quarters"]
        sub = ctx[ctx["quarter_end"] >= quarters[-k]] if k < len(quarters) else ctx

        def f(m, a=a, sub=sub):
            with C.timed(m):
                q = kumo_panel(sub, qry, a, seed)
            m["rmse_y"] = C.rmse(q["q500"], qry["y"])
            m["context_rows"] = len(sub)

        arms[name] = run_arm(a, f)
    return {"data_sha": kb.data_sha(ctx[GEN.FEATS + ["y"]]), "arms": arms, "baseline": pb}


def k1_17(spec, cell, opts):
    seed = cell["seed"]
    hist, truth, ctx, qry, is_test = panel(spec, seed)
    pb = panel_baseline(ctx, qry, truth, is_test)
    arms, preds = {}, {}
    for name, one in (("one_frame", True), ("two_frames", False)):
        a = arm_cfg(spec, name, opts)

        def f(m, a=a, one=one, name=name):
            with C.timed(m):
                q = kumo_panel(ctx, qry, a, seed, one_frame=one)
            preds[name] = q["q500"].to_numpy()
            m["rmse_y"] = C.rmse(q["q500"], qry["y"])

        arms[name] = run_arm(a, f)
    if "encoding_probe" in spec["arms"]:
        a = arm_cfg(spec, "encoding_probe", opts)
        lines = sorted(qry["line"].unique())
        half = lines[len(lines) // 2:]
        cases = {"all_lines": qry, "subset": qry[qry["line"].isin(half)].reset_index(drop=True),
                 "one_line": qry[qry["line"] == half[0]].reset_index(drop=True),
                 "unseen_line": qry[qry["line"] == half[0]].assign(line="L99").reset_index(drop=True)}

        def probe(m):
            diffs = {}
            for cname, q in cases.items():
                p1 = kumo_panel(ctx, q, a, seed, one_frame=True)["q500"].to_numpy()
                p2 = kumo_panel(ctx, q, a, seed, one_frame=False)["q500"].to_numpy()
                diffs[cname] = float(np.max(np.abs(p1 - p2)))
            m.update({f"max_abs_diff_{k}": v for k, v in diffs.items()},
                     max_abs_diff_any=max(diffs.values()))

        arms["encoding_probe"] = run_arm(a, probe)
    return {"data_sha": kb.data_sha(ctx[GEN.FEATS + ["y"]]), "arms": arms, "baseline": pb}


# ---------------------------------------------------------------- vendor experiments
def vendors(spec, seed):
    g = spec["generator"]
    return GEN.make_vendor_tables(n_vendors=g["n_vendors"], months=g["months"], seed=seed)


def vendor_classify(tr, te, a, seed, drop=("vendor_id", "anchor")):
    cols = [c for c in tr.columns if c not in drop]
    both = pd.concat([tr[cols], te[cols]], ignore_index=True)
    both["y"] = both["y"].astype(int)
    feats = [c for c in cols if c != "y"]
    xc, yc, xq = C.tables_one_frame(both.iloc[:len(tr)], both.iloc[len(tr):], feats, "y", {"y": "categorical"})
    return C.classify(xc, yc, xq, size=a["size"], num_estimators=a["num_estimators"], seed=seed)


def k1_10(spec, cell, opts):
    seed = cell["seed"]
    tabs = vendors(spec, seed)
    gbm = B.vendor_gbm_baseline(tabs, TRAIN_ANCHORS, TEST_ANCHOR, leak=False, seed=seed)
    tr, te = B.vendor_frame(tabs, TRAIN_ANCHORS), B.vendor_frame(tabs, [TEST_ANCHOR])
    a = arm_cfg(spec, "kumo", opts)

    def kumo(m):
        with C.timed(m):
            p = vendor_classify(tr, te, a, seed)
        m.update(B.binary_scores(te["y"].to_numpy(), p), n_context=len(tr), n_query=len(te))

    return {"data_sha": kb.data_sha(tr), "arms": {"kumo": run_arm(a, kumo), "gbm": fixed(spec["arms"]["gbm"], gbm)},
            "baseline": {"gbm": gbm}}


VENDOR_SOURCES = {"inc_90d": "incidents", "inc_180d": "incidents", "inc_365d": "incidents",
                  "inc_high_365d": "incidents", "days_since_inc": "incidents", "spend_180d": "spend",
                  "last_score": "assessments", "tier": "vendors", "category": "vendors", "country": "vendors",
                  "current_risk_rating": "vendors"}
VENDOR_TABLES = {"vendors": {"time_column": None, "primary_key": "vendor_id"},
                 "incidents": {"time_column": "opened_at", "primary_key": "incident_id", "keys": ["vendor_id"]},
                 "spend": {"time_column": "invoice_date", "primary_key": "invoice_id", "keys": ["vendor_id"]},
                 "assessments": {"time_column": "assessed_at", "primary_key": "assessment_id", "keys": ["vendor_id"]}}
STATIC_OK = {"tier": "set at onboarding", "category": "set at onboarding", "country": "set at onboarding"}


def k1_11(spec, cell, opts):
    seed = cell["seed"]
    tabs = vendors(spec, seed)
    arms, base = {}, {}
    for name, leak in (("clean", False), ("leaking", True)):
        a = arm_cfg(spec, name, opts)
        tr, te = B.vendor_frame(tabs, TRAIN_ANCHORS, leak), B.vendor_frame(tabs, [TEST_ANCHOR], leak)
        base[name] = B.vendor_gbm_baseline(tabs, TRAIN_ANCHORS, TEST_ANCHOR, leak=leak, seed=seed)

        def f(m, a=a, tr=tr, te=te):
            feats = {c: VENDOR_SOURCES[c] for c in tr.columns if c in VENDOR_SOURCES}
            g = guards.undated_table_columns(feats, VENDOR_TABLES, STATIC_OK)
            m["guard_fired"] = not g["ok"]
            m["guard_message"] = g["message"][:200]
            with C.timed(m):
                p = vendor_classify(tr, te, a, seed)
            m.update(B.binary_scores(te["y"].to_numpy(), p))

        arms[name] = run_arm(a, f)
    clean, leaky = arms["clean"]["metrics"].get("auroc"), arms["leaking"]["metrics"].get("auroc")
    if clean is not None and leaky is not None:
        arms["leaking"]["metrics"]["auroc_inflation"] = leaky - clean
    return {"data_sha": None, "arms": arms, "baseline": {"gbm_clean": base["clean"], "gbm_leaking": base["leaking"]}}


def k1_12(spec, cell, opts):
    from sklearn.isotonic import IsotonicRegression
    seed = cell["seed"]
    tabs = vendors(spec, seed)
    ctx = B.vendor_frame(tabs, TRAIN_ANCHORS[:-1])
    cal = B.vendor_frame(tabs, [TRAIN_ANCHORS[-1]])
    te = B.vendor_frame(tabs, [TEST_ANCHOR])
    rng = np.random.default_rng(seed)
    arms = {}
    for name in [n for n in ("natural", "oversampled", "undersampled") if n in spec["arms"]]:
        a = arm_cfg(spec, name, opts)
        c = ctx
        pos, neg = ctx[ctx["y"]], ctx[~ctx["y"]]
        if name == "oversampled":       # duplicate positive rows up to the target share
            need = int(round(a["positive_share"] * len(neg) / (1 - a["positive_share"])))
            c = pd.concat([neg, pos.sample(need, replace=True, random_state=seed)], ignore_index=True)
            c = c.sample(frac=1.0, random_state=seed).reset_index(drop=True)
        elif name == "undersampled":    # drop negative rows down to the target share: no duplicates
            keep = int(round(len(pos) * (1 - a["positive_share"]) / a["positive_share"]))
            c = pd.concat([pos, neg.sample(keep, replace=False, random_state=seed)], ignore_index=True)
            c = c.sample(frac=1.0, random_state=seed).reset_index(drop=True)

        def f(m, a=a, c=c):
            q = pd.concat([cal, te], ignore_index=True)
            with C.timed(m):
                p = vendor_classify(c, q, a, seed)
            p_cal, p_te = p[:len(cal)], p[len(cal):]
            y_te, y_cal = te["y"].to_numpy().astype(float), cal["y"].to_numpy().astype(float)
            iso = IsotonicRegression(out_of_bounds="clip").fit(p_cal, y_cal)
            m.update(B.binary_scores(te["y"].to_numpy(), p_te), context_positive_share=float(c["y"].mean()),
                     mean_pred=float(p_te.mean()), brier=float(np.mean((p_te - y_te) ** 2)),
                     brier_isotonic=float(np.mean((iso.predict(p_te) - y_te) ** 2)))

        arms[name] = run_arm(a, f)
    return {"data_sha": kb.data_sha(ctx), "arms": arms, "baseline": None}


def _tt(df, stypes, device="cpu"):
    """TableTensor for the relational path: built on CPU (the PyG lib sampler needs CPU data, rel-sampler-cpu),
    float64 cast first so the sampled tables can later move to MPS (ops-mps-float64)."""
    import sdm
    return sdm.TableTensor.from_pandas(df=C.for_device(df.reset_index(drop=True)), stypes=stypes, device=device)


def relational_sample(tabs, tr, te, num_neighbors=(64,)):
    """RelationalData on CPU from the vendor tables (current_risk_rating dropped: undated), then the context
    and query task tables sampled as of each row's anchor. -> (context sample, query sample)"""
    import sdm
    v = tabs["vendors"].drop(columns=["current_risk_rating"])
    ids = {"incidents": "incident_id", "spend": "invoice_id", "assessments": "assessment_id"}
    tables = {"vendors": _tt(v, sdm.infer_stypes(v, overrides={"vendor_id": "id"}))}
    for name, pk in ids.items():
        tables[name] = _tt(tabs[name], sdm.infer_stypes(tabs[name], overrides={"vendor_id": "id", pk: "id"}))
    data = sdm.RelationalData(tables=tables, relationships=[
        {"left_table": t, "left_columns": "vendor_id", "right_table": "vendors", "right_columns": "vendor_id"}
        for t in ids])
    sampler = sdm.relational.RelationalSampler(data, time_columns={
        "incidents": "opened_at", "spend": "invoice_date", "assessments": "assessed_at"})
    link = {"task_columns": "vendor_id", "table": "vendors", "table_columns": "vendor_id"}

    def task(frame):
        df = frame[["vendor_id", "anchor", "y"]].copy()
        df["y"] = df["y"].astype(int)
        t = _tt(df, sdm.infer_stypes(df, overrides={"vendor_id": "id", "y": "categorical"}))
        return sampler.sample(t, link, num_neighbors=list(num_neighbors), task_time_column="anchor")

    return task(tr), task(te.assign(y=False))


def relational_forward(sc, sq, seed):
    """KumoRelational on C.DEVICE with the sampled tables moved there. -> P(y=1) for the query rows."""
    import torch
    model = C.model("KumoRelational", task="classification")
    dev = C.DEVICE
    ctx_t, qry_t = sc.task_table.to(dev), sq.task_table.to(dev)
    with torch.no_grad():
        out = model(x_context=ctx_t.drop_columns("y"), y_context=ctx_t[:, "y"], x_query=qry_t.drop_columns("y"),
                    related_context_tables=sc.related_tables.to(dev),
                    related_query_tables=sq.related_tables.to(dev), num_estimators=1, generator=C.gen(seed))
    return out.to_arrow().to_pandas()["1"].to_numpy()


MPS_MISSING_OP = "_convert_indices_from_coo_to_csr"


def mps_forward_probe(seed):
    """Run rel_mps_probe.py (a 200-vendor KumoRelational forward on MPS) in a fresh process twice: without
    PYTORCH_ENABLE_MPS_FALLBACK and with it set to 1. The variable must be set before torch starts."""
    script = Path(__file__).resolve().parents[1] / "rel_mps_probe.py"
    out = {}
    for label, fallback in (("no_fallback", None), ("fallback", "1")):
        env = {k: v for k, v in os.environ.items() if k != "PYTORCH_ENABLE_MPS_FALLBACK"}
        env["KUMO_DEVICE"] = "mps"
        if fallback:
            env["PYTORCH_ENABLE_MPS_FALLBACK"] = fallback
        proc = subprocess.run([sys.executable, str(script), str(seed)], env=env, capture_output=True, text=True,
                              timeout=1800)
        lines = [ln for ln in proc.stdout.splitlines() if ln.startswith("{")]
        res = json.loads(lines[-1]) if lines else {"ok": False, "error": (proc.stderr or "")[-300:]}
        out[f"mps_{label}_ok"] = bool(res.get("ok"))
        out[f"mps_{label}_error"] = (res.get("error") or "")[:300] or None
    out["mps_forward_op_missing"] = (not out["mps_no_fallback_ok"]) and MPS_MISSING_OP in (
        out["mps_no_fallback_error"] or "")
    out["mps_fallback_works"] = out["mps_fallback_ok"]
    return out


def k1_15(spec, cell, opts):
    """In-process KumoRelational: sampled related tables, against flat Kumo Tabular on the same anchors."""
    import sdm
    seed = cell["seed"]
    tabs = vendors(spec, seed)
    anchors = TRAIN_ANCHORS[-3:]          # pretraining scope: up to 10,000 context examples
    tr, te = B.vendor_frame(tabs, anchors), B.vendor_frame(tabs, [TEST_ANCHOR])
    arms = {}
    af = arm_cfg(spec, "flat_tabular", opts)

    def flat(m):
        with C.timed(m):
            p = vendor_classify(tr, te, af, seed)
        m.update(B.binary_scores(te["y"].to_numpy(), p), n_context=len(tr))

    arms["flat_tabular"] = run_arm(af, flat)
    ar = dict(spec["arms"]["relational"])

    def rel(m):
        def tt(df, stypes, device="cpu"):
            # The sampler (PyG lib backend) needs CPU data; floats are cast for a later move to MPS.
            return sdm.TableTensor.from_pandas(df=C.for_device(df.reset_index(drop=True)), stypes=stypes,
                                               device=device)

        if C.DEVICE != "cpu":            # does the sampler accept data on the model's device?
            tiny = tabs["incidents"].head(50)
            try:
                probe = sdm.RelationalData(
                    tables={"incidents": tt(tiny, sdm.infer_stypes(tiny, overrides={"vendor_id": "id",
                                            "incident_id": "id"}), device=C.DEVICE)}, relationships=[])
                sdm.relational.RelationalSampler(probe, time_columns={"incidents": "opened_at"}).sample(
                    tt(tiny[["incident_id", "opened_at"]], sdm.infer_stypes(tiny[["incident_id", "opened_at"]],
                       overrides={"incident_id": "id"}), device=C.DEVICE),
                    {"task_columns": "incident_id", "table": "incidents", "table_columns": "incident_id"},
                    num_neighbors=[1], task_time_column="opened_at")
                m["sampler_requires_cpu"] = False
            except ValueError as error:
                m["sampler_requires_cpu"] = "requires input data on CPU" in str(error)
                m["sampler_device_error"] = str(error)[:200]
        # pyg-lib: does sdm declare it, and does the sampler refuse to build without it?
        import importlib.metadata as md
        reqs = md.requires("structured-data-models") or []
        m["pyg_lib_not_declared"] = not any(r.lower().replace("_", "-").startswith("pyg-lib") for r in reqs)
        try:
            m["pyg_lib_version"] = md.version("pyg-lib")
        except md.PackageNotFoundError:
            m["pyg_lib_version"] = None
        tiny = tabs["incidents"].head(50)
        tiny_data = sdm.RelationalData(tables={"incidents": tt(tiny, sdm.infer_stypes(tiny, overrides={
            "vendor_id": "id", "incident_id": "id"}))}, relationships=[])
        saved = sys.modules.get("pyg_lib")
        sys.modules["pyg_lib"] = None          # makes `import pyg_lib` raise ImportError
        try:
            sdm.relational.RelationalSampler(tiny_data, time_columns={"incidents": "opened_at"})
            m["sampler_needs_pyg_lib"] = False
        except ImportError as error:
            m["sampler_needs_pyg_lib"] = "pyg_lib" in str(error)
        finally:
            if saved is None:
                del sys.modules["pyg_lib"]
            else:
                sys.modules["pyg_lib"] = saved
        if C.DEVICE.startswith("mps"):   # the forward on MPS, without and with the CPU fallback
            m.update(mps_forward_probe(seed))
            m["mps_fallback_env"] = os.environ.get("PYTORCH_ENABLE_MPS_FALLBACK")
        with C.timed(m):
            sc, sq = relational_sample(tabs, tr, te)
            after = 0
            for tname, tcol in (("incidents", "opened_at"), ("spend", "invoice_date"),
                                ("assessments", "assessed_at")):
                rel_tab = sq.related_tables.tables.get(tname)
                if rel_tab is not None:
                    times = pd.to_datetime(rel_tab.to_arrow().to_pandas()[tcol])
                    after += int((times > TEST_ANCHOR).sum())
                    m[f"query_related_rows_{tname}"] = int(len(times))
            m["related_rows_after_anchor"] = after
            m["no_related_row_after_anchor"] = after == 0
            p = relational_forward(sc, sq, seed)
        m.update(B.binary_scores(te["y"].to_numpy(), p), n_context=len(tr))

    arms["relational"] = run_arm(ar, rel)
    gbm = B.vendor_gbm_baseline(tabs, anchors, TEST_ANCHOR, leak=False, seed=seed)
    return {"data_sha": kb.data_sha(tr), "arms": arms, "baseline": {"gbm_same_anchors": gbm}}


# ---------------------------------------------------------------- forecasting
def weekly(spec, seed):
    return GEN.make_weekly_series(n_weeks=spec["generator"]["n_weeks"], seed=seed)


ORIGINS = [587 + 13 * k for k in range(8)]
H = 13


def kf_forecast(y, x, alpha, cc, horizon=H, x_future=None):
    import torch
    m = C.model("KumoForecast", cross_channel=cc)
    xc = torch.tensor(np.asarray(x, np.float32).reshape(len(y), -1))
    yc = torch.tensor(np.asarray(y, np.float32).reshape(-1, 1))
    xq = torch.empty(horizon, 0) if x_future is None else torch.tensor(np.asarray(x_future, np.float32).reshape(horizon, -1))
    with torch.no_grad():
        out = m(x_context=xc, y_context=yc, x_query=xq, alpha=alpha, k=64)
    return out.numerical.cpu().numpy()[:, 0]


def k1_13(spec, cell, opts):
    from statsmodels.tsa.holtwinters import ExponentialSmoothing
    seed = cell["seed"]
    df, truth = weekly(spec, seed)
    y, x = df["y"].to_numpy(), df["backlog"].to_numpy()
    scale = {o: float(np.mean(np.abs(y[52:o] - y[:o - 52]))) for o in ORIGINS}
    arms = {}

    def mase(pred_fn):
        errs = []
        for o in ORIGINS:
            errs.append(float(np.mean(np.abs(pred_fn(o) - y[o:o + H]))) / scale[o])
        return float(np.mean(errs))

    for name, a in spec["arms"].items():
        if name == "covariate_probe":
            continue
        if a.get("model") == "KumoForecast":
            def f(m, a=a):
                g = guards.retrieval_inactive(a["alpha"], ORIGINS[0], H)
                m["retrieval_guard_ok"] = g["ok"]
                with C.timed(m):
                    m["mase"] = mase(lambda o: kf_forecast(y[:o], x[:o], a["alpha"], a["cross_channel"]))
        elif name == "seasonal_naive":
            def f(m):
                m["mase"] = mase(lambda o: y[o - 52:o - 52 + H])
        else:
            def f(m):
                def ets(o):
                    fit = ExponentialSmoothing(y[:o], trend="add", seasonal="add", seasonal_periods=52).fit()
                    return fit.forecast(H)
                with C.timed(m):
                    m["mase"] = mase(ets)
        arms[name] = run_arm(dict(a), f)

    def probe(m):
        o = ORIGINS[0]
        perm = np.random.default_rng(seed).permutation(x[:o])
        diffs = {}
        for cc in (True, False):
            f1 = kf_forecast(y[:o], x[:o], 1.0, cc)
            f2 = kf_forecast(y[:o], perm, 1.0, cc)
            diffs[cc] = float(np.max(np.abs(f1 - f2)))
        m.update(max_diff_cross_channel_on=diffs[True], max_diff_cross_channel_off=diffs[False],
                 matters_only_with_cross_channel=diffs[False] < 1e-6 and diffs[True] > 1e-6)

    arms["covariate_probe"] = run_arm(dict(spec["arms"]["covariate_probe"]), probe)
    return {"data_sha": kb.data_sha(df), "arms": arms,
            "baseline": {"seasonal_naive": arms["seasonal_naive"]["metrics"].get("mase"),
                         "ets": arms["ets"]["metrics"].get("mase")}}


def k1_14(spec, cell, opts):
    import torch
    seed = cell["seed"]
    df, truth = weekly(spec, seed)
    y, x = df["y"].to_numpy(), df["backlog"].to_numpy()
    o = 600
    base_path = x[o:o + H]
    shock = 2 * float(np.std(x[:o]))
    shocked = base_path + shock
    expected = truth["beta"] * shock                       # effect from step lead + 1 onward
    later = slice(truth["lead"], H)
    arms = {}

    def chronos(m):
        c2 = C.model("Chronos2")
        t = lambda a: torch.tensor(np.asarray(a, np.float32).reshape(len(a), -1))
        with torch.no_grad():
            fb = c2(x_context=t(x[:o]), y_context=t(y[:o]), x_query=t(base_path)).to_arrow().to_pandas()
            fs = c2(x_context=t(x[:o]), y_context=t(y[:o]), x_query=t(shocked)).to_arrow().to_pandas()
        med = [c for c in fb.columns if c.endswith("__q50")][0]
        delta = float(np.mean(fs[med].to_numpy()[later] - fb[med].to_numpy()[later]))
        m.update(mean_shift_after_lead=delta, expected_shift=expected, moved_true_direction=delta > 0,
                 shift_share_of_expected=delta / expected)

    def kumo(m):
        fb = kf_forecast(y[:o], x[:o], 1.0, True, x_future=base_path)
        fs = kf_forecast(y[:o], x[:o], 1.0, True, x_future=shocked)
        diff = float(np.max(np.abs(fs - fb)))
        m.update(max_abs_shift=diff, expected_shift=expected, unmoved=diff < 1e-6)

    arms["chronos2"] = run_arm(dict(spec["arms"]["chronos2"]), chronos)
    arms["kumo_forecast"] = run_arm(dict(spec["arms"]["kumo_forecast"]), kumo)
    return {"data_sha": kb.data_sha(df), "arms": arms, "baseline": None}


# ---------------------------------------------------------------- explanation
def k1_16(spec, cell, opts):
    import torch
    from sdm.explain import GradientExplainer
    seed = cell["seed"]
    noise = [f"noise_{i}" for i in range(1, spec["generator"]["noise_columns"] + 1)]

    def add_noise(hist, truth, rng):
        for c in noise:
            hist[c] = rng.normal(0, 1, len(hist))

    hist, truth, ctx, qry, is_test = panel(spec, seed, add_noise)
    a = dict(spec["arms"]["kumo"])
    feats = GEN.FEATS + noise

    def f(m):
        xc, yc, xq = C.tables_one_frame(ctx, qry, feats, "y", PANEL_OV)
        mdl = C.model("KumoTabular", task="regression", size=a["size"])
        with C.timed(m):
            res = GradientExplainer().explain(mdl, xq[:a["query_rows"]], x_context=xc[:a["context_rows"]],
                                              y_context=yc[:a["context_rows"]], generator=C.gen(seed))
        attr = res[0] if isinstance(res, tuple) else res
        names = _attr_names(res, xq)
        arr = attr.numerical if hasattr(attr, "numerical") else attr
        arr = arr.detach().cpu().numpy() if hasattr(arr, "detach") else np.asarray(arr)
        imp = np.abs(arr).reshape(-1, arr.shape[-1]).mean(axis=0)
        order = [names[i] for i in np.argsort(-imp)] if names else []
        m.update(attribution_shape=list(arr.shape), feature_order=order, names_source=_attr_names.source,
                 importance={n: float(v) for n, v in zip(names or [], imp)})
        if names and "gdp_g" in names:
            m["noise_below_gdp_g"] = all(order.index(c) > order.index("gdp_g") for c in noise)
            m["gdp_g_rank"] = order.index("gdp_g") + 1
            m["best_noise_rank"] = min(order.index(c) for c in noise) + 1

    return {"data_sha": kb.data_sha(ctx[feats + ["y"]]), "arms": {"kumo": run_arm(a, f)}, "baseline": None}


def _attr_names(res, xq):
    """Feature names for the attribution's last axis, from the result when it carries them."""
    _attr_names.source = None
    if isinstance(res, tuple):
        for part in res[1:]:
            if isinstance(part, (list, tuple)) and part and all(isinstance(s, str) for s in part):
                _attr_names.source = "explainer result"
                return list(part)
    attr = res[0] if isinstance(res, tuple) else res
    if hasattr(attr, "columns") and isinstance(attr.columns, dict):
        names = [c for group in attr.columns.values() for c in group]
        if names:
            _attr_names.source = "attribution TableTensor.columns"
            return names
    return None


# ---------------------------------------------------------------- ops
def k1_18(spec, cell, opts):
    code = ("import sdm; "
            "sdm.models.KumoTabular(task='regression', size='small'); print('ok KumoTabular small'); "
            "sdm.models.KumoTabular(task='regression', size='large'); print('ok KumoTabular large'); "
            "sdm.models.KumoForecast(); print('ok KumoForecast'); "
            "sdm.models.Chronos2(); print('ok Chronos2')")

    def f(m):
        p = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=600,
                           env={**os.environ, "HF_HUB_OFFLINE": "1"})
        loaded = [x[3:] for x in p.stdout.splitlines() if x.startswith("ok ")]
        m.update(loaded=loaded, all_loaded=p.returncode == 0 and len(loaded) == 4,
                 stderr_tail=p.stderr.strip().splitlines()[-1][:300] if p.returncode else "")

    return {"data_sha": None, "arms": {"offline": run_arm(dict(spec["arms"]["offline"]), f)}, "baseline": None}


# ---------------------------------------------------------------- K1-21 Chronos-2 on one long series
def k1_21(spec, cell, opts):
    """K1-13's series, seeds and origins: Chronos-2 without covariates against Kumo Forecast and the baselines."""
    import torch
    from statsmodels.tsa.holtwinters import ExponentialSmoothing
    seed = cell["seed"]
    df, truth = weekly(spec, seed)
    y, x = df["y"].to_numpy(), df["backlog"].to_numpy()
    scale = {o: float(np.mean(np.abs(y[52:o] - y[:o - 52]))) for o in ORIGINS}

    def mase(pred_fn):
        return float(np.mean([np.mean(np.abs(np.asarray(pred_fn(o)).ravel() - y[o:o + H])) / scale[o] for o in ORIGINS]))

    def chronos(o):
        m = C.model("Chronos2")
        with torch.no_grad():
            out = m(x_context=torch.empty(o, 0), y_context=torch.tensor(y[:o], dtype=torch.float32).reshape(-1, 1),
                    x_query=torch.empty(H, 0)).to_arrow().to_pandas()
        return out[[c for c in out.columns if c.endswith("q50")][0]].to_numpy()

    def ets(o):
        return ExponentialSmoothing(y[:o], trend="add", seasonal="add", seasonal_periods=52).fit().forecast(H)

    fns = {"chronos2": chronos, "kumo_forecast": lambda o: kf_forecast(y[:o], x[:o], 1.0, True),
           "seasonal_naive": lambda o: y[o - 52:o - 52 + H], "ets": ets}
    arms = {}
    for name, fn in fns.items():
        def f(m, fn=fn):
            with C.timed(m):
                m["mase"] = mase(fn)
        arms[name] = run_arm(dict(spec["arms"][name]), f)
    return {"data_sha": kb.data_sha(df), "arms": arms,
            "baseline": {k: arms[k]["metrics"].get("mase") for k in ("seasonal_naive", "ets")}}


# ---------------------------------------------------------------- K1-22 a leading covariate
def _cover(bands, actual, lo, hi, steps=None):
    """Share of actuals inside the [q{lo}, q{hi}] band over the given steps (all when None)."""
    cl = [c for c in bands.columns if str(c).endswith(f"q{lo:02d}")][0]
    ch = [c for c in bands.columns if str(c).endswith(f"q{hi:02d}")][0]
    a, l, h = np.asarray(actual, float), bands[cl].to_numpy(float), bands[ch].to_numpy(float)
    k = slice(None) if steps is None else steps
    return ((a[k] >= l[k]) & (a[k] <= h[k])).astype(float)


def k1_22(spec, cell, opts):
    """K1-13's series, seeds and origins with no future backlog path: Chronos-2 alone against the
    skill's tool forecast.chronos2_lead (backlog shifted by the lead found on the history before each
    origin; r2: calendar profile removed before correlating, y mixed over 10 quantile paths of the
    covariate). chronos2_lead_median plugs in the covariate's median path (the r1 tool). null_lead runs
    the tool on an AR(1) unrelated to y; calendar_null_lead on an AR(1) that shares only y's quarter-end
    spike; chronos2_oracle gives Chronos-2 the true future of the shifted backlog (an upper bound)."""
    import forecast as F
    seed = cell["seed"]
    df, truth = weekly(spec, seed)
    y, x = df["y"].to_numpy(), df["backlog"].to_numpy()
    null = GEN._ar1(np.random.default_rng(10_000 + seed), len(y), 10.0, 0.85, 2.0)
    weeks = pd.DatetimeIndex(df["week"])
    q_end = np.asarray((weeks + pd.Timedelta(days=7)).quarter != weeks.quarter, float)
    calendar = GEN._ar1(np.random.default_rng(20_000 + seed), len(y), 10.0, 0.85, 2.0) + 5.0 * q_end
    lag = int(truth["lead"])
    scale = {o: float(np.mean(np.abs(y[52:o] - y[:o - 52]))) for o in ORIGINS}
    dev = C.DEVICE
    after = slice(lag, H)

    def score(m, preds, bands=None):
        m["mase"] = float(np.mean([np.mean(np.abs(preds[o] - y[o:o + H])) / scale[o] for o in ORIGINS]))
        if bands:
            c90 = np.vstack([_cover(bands[o], y[o:o + H], 5, 95) for o in ORIGINS])
            m["cover90"] = float(c90.mean())
            m["cover90_by_step"] = [round(float(v), 4) for v in c90.mean(0)]
            m["cover90_after"] = float(c90[:, after].mean())
            m["cover90_after_gap"] = abs(m["cover90_after"] - 0.90)
            m["cover50"] = float(np.mean([_cover(bands[o], y[o:o + H], 25, 75).mean() for o in ORIGINS]))

    def alone(m):
        with C.timed(m):
            bands = {o: F.chronos2(y[:o], horizon=H, device=dev) for o in ORIGINS}
        score(m, {o: F.median(b) for o, b in bands.items()}, bands)

    def with_lead(cov, key):
        cfg = spec["arms"][key]

        def f(m):
            bands, infos = {}, []
            with C.timed(m):
                for o in ORIGINS:
                    b, info = F.chronos2_lead(y[:o], cov[:o], H, max_lag=cfg["max_lag"], gate=cfg["gate"],
                                              paths=cfg.get("paths", "mixture"), validate=cfg.get("validate", 0),
                                              device=dev)
                    bands[o] = b
                    infos.append(info)
            score(m, {o: F.median(b) for o, b in bands.items()}, bands)
            m["lags"] = [i["lag"] for i in infos]
            m["r"] = [round(i["r"], 3) for i in infos]
            m["used_share"] = float(np.mean([i["use"] for i in infos]))
            m["lead_found"] = all(i["use"] and i["lag"] == lag for i in infos)
            m["lag_found"] = all(i["lag"] == lag for i in infos)
            m["rejected_by_validation"] = int(sum(i.get("rejected_by") == "validation" for i in infos))
        return f

    def oracle(m):
        shifted = np.r_[np.full(lag, x[0]), x[:-lag]]
        with C.timed(m):
            bands = {o: F.chronos2(y[:o], x_hist=shifted[:o], x_future=shifted[o:o + H], device=dev) for o in ORIGINS}
        score(m, {o: F.median(b) for o, b in bands.items()}, bands)

    def naive(m):
        m["mase"] = float(np.mean([np.mean(np.abs(y[o - 52:o - 52 + H] - y[o:o + H])) / scale[o] for o in ORIGINS]))

    fns = {"chronos2": alone, "chronos2_lead": with_lead(x, "chronos2_lead"),
           "chronos2_lead_median": with_lead(x, "chronos2_lead_median"), "chronos2_oracle": oracle,
           "null_lead": with_lead(null, "null_lead"), "calendar_null_lead": with_lead(calendar, "calendar_null_lead"),
           "seasonal_naive": naive}
    if "chronos2_lead_novalidate" in spec["arms"]:
        fns["chronos2_lead_novalidate"] = with_lead(x, "chronos2_lead_novalidate")
    arms = {name: run_arm(dict(spec["arms"][name]), fn) for name, fn in fns.items() if name in spec["arms"]}
    return {"data_sha": kb.data_sha(df), "arms": arms, "baseline": {"seasonal_naive": arms["seasonal_naive"]["metrics"].get("mase")}}


# ---------------------------------------------------------------- K1-20 tuning protocol
def _last_quarters(frame, k):
    qs = np.sort(frame["quarter_end"].unique())
    return frame if k is None or k >= len(qs) else frame[frame["quarter_end"] >= qs[-k]]


def _setting(g):
    return f"{g['size']}/est{g['num_estimators']}/ctx{g['context_quarters'] or 'all'}"


def k1_20(spec, cell, opts):
    """Grid search on a validation block cut from the end of the context, then the test block read
    for the pick and the default. query_tuned keeps the best grid setting on the test rows: the score
    that tuning on query rows would report. It is measured only and drives no choice."""
    seed = cell["seed"]
    hist, truth, ctx, qry, is_test = panel(spec, seed)
    pb = panel_baseline(ctx, qry, truth, is_test)
    nv = spec["generator"]["n_test_q"]
    qs = np.sort(ctx["quarter_end"].unique())
    vctx, vqry = ctx[ctx["quarter_end"] < qs[-nv]], ctx[ctx["quarter_end"] >= qs[-nv]]
    grid = [dict(g) for g in spec["grid"]]
    val, test = {}, {}

    def rmse_of(c, q, g):
        out = kumo_panel(_last_quarters(c, g["context_quarters"]), q, g, seed)
        return C.rmse(out["q500"], q["y"])

    def validation(m):
        with C.timed(m):
            for g in grid:
                val[_setting(g)] = rmse_of(vctx, vqry, g)
        m["validation_rmse"] = dict(val)
        m["validation_rows"] = len(vqry)

    def default(m):
        g = spec["arms"]["default"]
        with C.timed(m):
            test[_setting(g)] = rmse_of(ctx, qry, g)
        m["rmse_y"] = test[_setting(g)]

    def tuned(m):
        if not val:
            raise RuntimeError("validation arm produced no scores")
        pick = min(val, key=val.get)
        g = next(g for g in grid if _setting(g) == pick)
        with C.timed(m):
            test.setdefault(pick, rmse_of(ctx, qry, g))
        m.update(rmse_y=test[pick], pick=pick, pick_is_default=pick == _setting(spec["arms"]["default"]),
                 validation_rmse_of_pick=val[pick])

    def query_tuned(m):
        if not val:
            raise RuntimeError("validation arm produced no scores")
        with C.timed(m):
            for g in grid:
                test.setdefault(_setting(g), rmse_of(ctx, qry, g))
        best = min(test, key=test.get)
        pick = min(val, key=val.get)
        m.update(rmse_y=test[best], best_on_test=best, test_rmse=dict(test),
                 optimism_pct=100 * (test[pick] - test[best]) / test[pick],
                 validation_pick_is_test_best=best == pick)

    arms = {"validation": run_arm(spec["arms"]["validation"], validation),
            "default": run_arm(spec["arms"]["default"], default),
            "tuned": run_arm(spec["arms"]["tuned"], tuned),
            "query_tuned": run_arm(spec["arms"]["query_tuned"], query_tuned)}
    return {"data_sha": kb.data_sha(ctx[GEN.FEATS + ["y"]]), "arms": arms, "baseline": pb}


REGISTRY = {"K1-00": k1_00, "K1-01": k1_01, "K1-02": k1_02, "K1-03": k1_03, "K1-04": k1_04, "K1-05": k1_05,
            "K1-06": k1_06, "K1-07": k1_07, "K1-08": k1_08, "K1-09": k1_09, "K1-10": k1_10, "K1-11": k1_11,
            "K1-12": k1_12, "K1-13": k1_13, "K1-14": k1_14, "K1-15": k1_15, "K1-16": k1_16, "K1-17": k1_17,
            "K1-18": k1_18, "K1-19": k1_01, "K1-20": k1_20, "K1-21": k1_21, "K1-22": k1_22, "K1-29": k1_22}   # K1-29: the shipped tool on fresh seeds     # K1-19: K1-01's protocol on fresh seeds
