"""Reference check for the kumo skill handoff.

Runs without model weights and without a GPU or network:
  A. reproducible baselines on the two synthetic datasets (numbers must match exactly)
  B. API contracts of structured-data-models, exercised with random weights
     (pretrained=False): shapes, column names, errors. Predictions are meaningless.
  C. graph construction for the vendor tables with the relational client, offline

Usage:  python reference_check.py            (about 2 minutes on one core)
Set KUMO_REAL_WEIGHTS=1 to load real weights instead of random ones in part B.
"""
from __future__ import annotations

import os
import sys
import time
import warnings

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import baselines as B  # noqa: E402
import generators as G  # noqa: E402

PRETRAINED = os.environ.get("KUMO_REAL_WEIGHTS") == "1"
results = []


def check(name, fn):
    t0 = time.time()
    try:
        msg = fn()
        results.append((name, "PASS", msg))
        print(f"PASS  {name}: {msg}  [{time.time() - t0:.1f}s]", flush=True)
    except Exception as e:  # a failed contract is a finding, not a crash
        results.append((name, "FAIL", repr(e)[:300]))
        print(f"FAIL  {name}: {repr(e)[:300]}  [{time.time() - t0:.1f}s]", flush=True)


# ---------------------------------------------------------------- part A
print("== A. baselines on synthetic data (no Kumo) ==")
hist, truth = G.make_macro_panel(n_lines=12, n_q=100, seed=0)
ctx, qry, is_test = G.split_panel(hist, n_test_q=16)
pb = B.panel_baselines(ctx, qry, truth["y_mean"][is_test])
print(f"panel: context rows={len(ctx)} query rows={len(qry)} lines={hist['line'].nunique()}")
print("panel RMSE of quarterly log growth:", {k: round(v, 5) for k, v in pb.items()})

tabs = G.make_vendor_tables(n_vendors=3000, months=48, seed=0)
print("vendor tables:", {k: len(v) for k, v in tabs.items()})
train_anchors = pd.date_range("2024-07-01", "2025-10-01", freq="QS")
test_anchor = pd.Timestamp("2026-04-01")
vb = B.vendor_gbm_baseline(tabs, train_anchors, test_anchor, leak=False)
vl = B.vendor_gbm_baseline(tabs, train_anchors, test_anchor, leak=True)
print("vendor GBM, clean  :", {k: round(v, 4) for k, v in vb.items()})
print("vendor GBM, leaking:", {k: round(v, 4) for k, v in vl.items()})

# ---------------------------------------------------------------- part B
print(f"== B. structured-data-models contracts (pretrained={PRETRAINED}) ==")
import torch  # noqa: E402

torch.set_num_threads(int(os.environ.get("KUMO_THREADS", "1")))
import sdm  # noqa: E402

warnings.simplefilter("default")
dev = "cuda" if torch.cuda.is_available() else "cpu"
print("sdm", sdm.__version__, "| torch", torch.__version__, "| device", dev, "| python", sys.version.split()[0])
f32 = dict(dtype=torch.float32, device=dev)


def panel_tables():
    both = pd.concat([ctx[G.FEATS + ["y"]], qry[G.FEATS].assign(y=np.nan)], ignore_index=True)
    table = sdm.TableTensor.from_pandas(
        df=both,
        stypes=sdm.infer_stypes(both, overrides={"line": "categorical", "qtr": "categorical"}),
        device=dev)
    n = len(ctx)
    return table[:n].drop_columns("y"), table[:n, "y"], table[n:].drop_columns("y")


def b1_tabular_regression():
    xc, yc, xq = panel_tables()
    model = sdm.models.KumoTabular(task="regression", size="small", pretrained=PRETRAINED, device=dev)
    with torch.no_grad():
        out = model(x_context=xc, y_context=yc, x_query=xq, num_estimators=2,
                    generator=torch.Generator(device=dev).manual_seed(7))
    df = out.to_arrow().to_pandas()
    assert df.shape == (len(qry), 999), df.shape
    assert {"q001", "q050", "q500", "q950", "q999"} <= set(df.columns)
    mono = bool((np.diff(df[["q050", "q500", "q950"]].to_numpy(), axis=1) >= 0).all())
    extra = ""
    if PRETRAINED:
        extra = f" | RMSE q500 vs y = {B.rmse(df['q500'], qry['y']):.5f}"
    return f"output {df.shape}, columns q001..q999, q050<=q500<=q950 on every row: {mono}{extra}"


def b2_tabular_classification():
    tr = B.vendor_frame(tabs, train_anchors[-2:])
    te = B.vendor_frame(tabs, [test_anchor])
    cols = [c for c in tr.columns if c not in ("vendor_id", "anchor")]
    both = pd.concat([tr[cols], te[cols]], ignore_index=True)
    both["y"] = both["y"].astype(int)
    table = sdm.TableTensor.from_pandas(df=both, stypes=sdm.infer_stypes(both, overrides={"y": "categorical"}),
                                        device=dev)
    n = len(tr)
    model = sdm.models.KumoTabular(task="classification", size="small", pretrained=PRETRAINED, device=dev)
    with torch.no_grad():
        out = model(x_context=table[:n].drop_columns("y"), y_context=table[:n, "y"],
                    x_query=table[n:].drop_columns("y"), num_estimators=1)
    df = out.to_arrow().to_pandas()
    p = df.to_numpy()
    # Column ORDER is not stable between runs (seen as ['0','1'] and ['1','0'] on the
    # same data), so always select the class by its label, never by position.
    p1 = df["1"].to_numpy()
    extra = ""
    if PRETRAINED:
        extra = f" | scores {B.binary_scores(te['y'].to_numpy(), p1)}"
    return (f"context {n} rows x {len(cols) - 1} features, output {df.shape}, "
            f"column labels {sorted(df.columns)} (order varies), "
            f"rows sum to 1: {bool(np.allclose(p.sum(1), 1, atol=1e-4))}{extra}")


def b3_fit_predict_cache():
    xc, yc, xq = panel_tables()
    model = sdm.models.KumoTabular(task="regression", size="small", pretrained=PRETRAINED, device=dev)
    with torch.no_grad():
        model.fit(x=xc, y=yc, num_estimators=1, generator=torch.Generator(device=dev).manual_seed(7))
        a = model.predict(xq).to_arrow().to_pandas()["q500"].to_numpy()
        b = model.predict(xq).to_arrow().to_pandas()["q500"].to_numpy()
        model.clear()
    return f"fit once, predict twice, max abs diff {float(np.max(np.abs(a - b))):.2e}"


def b4_forecast_needs_512():
    kf = sdm.models.KumoForecast(cross_channel=True, pretrained=PRETRAINED, device=dev)
    y = torch.randn(400, 1, **f32).cumsum(0)
    try:
        with torch.no_grad():
            kf(x_context=torch.empty(400, 0, **f32), y_context=y, x_query=torch.empty(13, 0, **f32))
    except ValueError as e:
        return f"400 rows refused: {str(e)[:90]}"
    raise AssertionError("400 context rows were accepted")


def b5_forecast_shapes_and_future_covariates():
    kf = sdm.models.KumoForecast(cross_channel=True, pretrained=PRETRAINED, device=dev)
    y = torch.randn(700, 1, **f32).cumsum(0)
    xc = torch.randn(700, 2, **f32)
    with torch.no_grad(), warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        out = kf(x_context=xc, y_context=y, x_query=torch.empty(13, 0, **f32), alpha=0.7, k=64)
        n_plain = len([x for x in w if "future covariates" in str(x.message)])
        kf(x_context=xc, y_context=y, x_query=torch.randn(13, 2, **f32))
        n_fut = len([x for x in w if "future covariates" in str(x.message)]) - n_plain
    assert tuple(out.numerical.shape) == (13, 1), out.numerical.shape
    assert n_fut >= 1, "no warning when future covariates were passed"
    return f"700 rows -> point forecast {tuple(out.numerical.shape)}; future covariates warned and ignored"


def b6_chronos2_future_covariates():
    c2 = sdm.models.Chronos2(pretrained=PRETRAINED, device=dev)
    y = torch.randn(100, 1, **f32).cumsum(0)
    xc, xq = torch.randn(100, 3, **f32), torch.randn(8, 3, **f32)
    with torch.no_grad():
        out = c2(x_context=xc, y_context=y, x_query=xq)
    df = out.to_arrow().to_pandas()
    return f"100 quarterly rows + 8-step scenario path -> output {df.shape}, first columns {list(df.columns)[:4]}"


def b7_gradient_explainer():
    from sdm.explain import GradientExplainer
    xc, yc, xq = panel_tables()
    model = sdm.models.KumoTabular(task="regression", size="small", pretrained=PRETRAINED, device=dev)
    res = GradientExplainer().explain(model, xq[:16], x_context=xc[:300], y_context=yc[:300])
    attr = res[0] if isinstance(res, tuple) else res
    shape = tuple(attr.size()) if hasattr(attr, "size") else type(attr).__name__
    return f"returned {type(res).__name__}; attribution table size {shape}"


for name, fn in [("B1 tabular regression quantiles", b1_tabular_regression),
                 ("B2 tabular classification probabilities", b2_tabular_classification),
                 ("B3 fit/predict cache", b3_fit_predict_cache),
                 ("B4 forecast refuses short history", b4_forecast_needs_512),
                 ("B5 forecast shapes, future covariates dropped", b5_forecast_shapes_and_future_covariates),
                 ("B6 chronos2 takes a scenario path", b6_chronos2_future_covariates),
                 ("B7 gradient explainer", b7_gradient_explainer)]:
    check(name, fn)

# ---------------------------------------------------------------- part C
print("== C. relational client, offline ==")


def c1_graph():
    import kumo_relational_client as krc
    from kumo_relational_client import relational
    T = relational.LocalTable
    graph = relational.Graph(tables=[
        T(tabs["vendors"], name="vendors", primary_key="vendor_id"),
        T(tabs["incidents"], name="incidents", primary_key="incident_id", time_column="opened_at"),
        T(tabs["contracts"], name="contracts", primary_key="contract_id",
          time_column="start_date", end_time_column="end_date"),
        T(tabs["assessments"], name="assessments", primary_key="assessment_id", time_column="assessed_at"),
        T(tabs["spend"], name="spend", primary_key="invoice_id", time_column="invoice_date"),
    ])
    for child in ["incidents", "contracts", "assessments", "spend"]:
        graph.link(child, "vendor_id", "vendors")
    graph.validate()
    return f"client {krc.__version__}: 5 tables, {len(graph.edges)} links, validate() passed"


check("C1 vendor graph builds and validates", c1_graph)

n_fail = sum(r[1] == "FAIL" for r in results)
print(f"== {len(results) - n_fail} passed, {n_fail} failed ==")
