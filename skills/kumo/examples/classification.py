"""Classification from linked tables: which vendors have an incident in the next 3 months?

The steps follow reference/explore.md, section Classification:
  1. Map the tables: which carry a time column (incidents, spend) and which do not (vendors).
  2. Build as-of features at each anchor from rows dated at or before it; the label from rows
     strictly after it. Context rows only where the label window has closed by the test anchor.
  3. Leak check: check_features() refuses a column from an undated table unless you give a reason;
     the planted current_risk_rating is computed from every month, future ones included.
  4. Base rate first; keep the natural class balance (never duplicate positives) and drop duplicate
     rows of any kind (a random 20 percent of duplicates cut AUROC in 9 of 10 seeds). Check the query
     against the context's range: tenure grows with time, so some query vendors sit past the longest
     tenure in the context. Within 1 SD of the range the response is nearly intact and the feature_range
     guard only names the column; rows further out it refuses, and those are clipped to the range.
  5. Baseline on the same rows: gradient boosting, plus a one-feature heuristic.
  6. Kumo Tabular, seeded, probabilities read by label.
  7. Report AUROC, PR-AUC and top-decile lift with the base rate; compare mean prediction and base rate.

Run:  python classification.py        (seconds on Apple MPS once the weights are cached; synthetic data, seed 0)
"""
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "tools"), str(HERE)]

import numpy as np                                                # noqa: E402
import pandas as pd                                               # noqa: E402
import torch                                                      # noqa: E402
from sklearn.ensemble import HistGradientBoostingClassifier       # noqa: E402
from sklearn.metrics import average_precision_score, roc_auc_score  # noqa: E402

import _synth as S                                                # noqa: E402
import guards as G                                                # noqa: E402
import tabular as T                                               # noqa: E402

DEVICE = "mps" if torch.backends.mps.is_available() else "cpu"
SEED, HORIZON, TEST_ANCHOR = 0, 3, 32
tabs = S.vendor_tables(SEED)
print(f"data: vendor tables seed {SEED}, sha " + ", ".join(f"{k} {S.sha16(v)}" for k, v in tabs.items())
      + f"; device {DEVICE}")

# 1. the tables and their time columns
META = {"vendors": {"time_column": None, "primary_key": "vendor_id"},
        "incidents": {"time_column": "month", "primary_key": None, "keys": ["vendor_id"]},
        "spend": {"time_column": "month", "primary_key": None, "keys": ["vendor_id"]}}


# 2. as-of features: rows dated <= anchor; label: any incident in (anchor, anchor + HORIZON]
def asof(anchor):
    v, inc, sp = tabs["vendors"], tabs["incidents"], tabs["spend"]
    f = v[v.onboarded_month <= anchor].copy()
    past = inc[inc.month <= anchor]
    win = lambda frame, k: frame[frame.month > anchor - k].groupby("vendor_id")     # noqa: E731
    f["tenure"] = anchor - f.onboarded_month
    f["inc_3m"] = f.vendor_id.map(win(past, 3).size()).fillna(0)
    f["inc_12m"] = f.vendor_id.map(win(past, 12).size()).fillna(0)
    f["severity_12m"] = f.vendor_id.map(win(past, 12).severity.sum()).fillna(0)
    f["months_since_incident"] = (anchor - f.vendor_id.map(past.groupby("vendor_id").month.max())).fillna(99)
    s = sp[sp.month <= anchor]
    f["spend_change"] = np.log(f.vendor_id.map(win(s, 3).amount.mean())
                               / f.vendor_id.map(win(s, 12).amount.mean())).fillna(0)
    future = inc[(inc.month > anchor) & (inc.month <= anchor + HORIZON)]
    f["label"] = f.vendor_id.isin(future.vendor_id).astype(int)
    f["anchor"] = anchor
    return f


ctx = pd.concat([asof(a) for a in range(12, TEST_ANCHOR - HORIZON + 1, 2)], ignore_index=True)
qry = asof(TEST_ANCHOR)
print(f"context {len(ctx)} rows (anchors 12-{TEST_ANCHOR - HORIZON}, label windows closed), "
      f"query {len(qry)} rows (anchor {TEST_ANCHOR})")

# 3. leak check before any model runs
SOURCES = {"tier": "vendors", "country": "vendors", "tenure": "vendors", "current_risk_rating": "vendors",
           "inc_3m": "incidents", "inc_12m": "incidents", "severity_12m": "incidents",
           "months_since_incident": "incidents", "spend_change": "spend"}
REASONS = {"tier": "set at onboarding, never updated", "country": "set at onboarding",
           "tenure": "derived from onboarded_month and the anchor"}
try:
    T.check_features(SOURCES, META, allow_columns=REASONS)
except G.GuardError as error:
    print("leak check refused:", error.result["message"][:150], "...")
SOURCES.pop("current_risk_rating")
T.check_features(SOURCES, META, allow_columns=REASONS)
FEATS = list(SOURCES)
print("leak check passed for", len(FEATS), "features")

# 4. base rate, duplicates, range
dups = int(ctx.duplicated().sum())
ctx = ctx.drop_duplicates().reset_index(drop=True)
print(f"duplicate context rows dropped: {dups}")
y = qry.label.to_numpy()
print(f"base rate: context {ctx.label.mean():.3f}, query {y.mean():.3f}")
past = G.feature_range(ctx[FEATS], qry[FEATS], FEATS)              # past the context the response fades
print("range check:", past["message"].split(". The")[0])
if not past["ok"]:
    for c in [c for c in FEATS if pd.api.types.is_numeric_dtype(ctx[c])]:
        qry[c] = qry[c].clip(ctx[c].min(), ctx[c].max())
    print("  clipped to the context range before every model, baselines included: no context row lies past it")


def scores(p):
    top = np.argsort(-p)[: max(1, len(p) // 10)]
    return {"auroc": roc_auc_score(y, p), "pr_auc": average_precision_score(y, p), "lift_top_decile": y[top].mean() / y.mean()}


# 5. baselines on the same rows (and what the leaked column would have done to one)
def gbm_scores(cols):
    enc = lambda f: f[cols].assign(**{c: f[c].astype("category").cat.codes for c in ("tier", "country") if c in cols})  # noqa: E731
    m = HistGradientBoostingClassifier(random_state=SEED).fit(enc(ctx), ctx.label)
    return m.predict_proba(enc(qry))[:, 1]


base = {"gbm": scores(gbm_scores(FEATS)), "heuristic_inc_3m": scores(qry.inc_3m.to_numpy() + 0.01 * qry.inc_12m)}
leaky = scores(gbm_scores(FEATS + ["current_risk_rating"]))["auroc"]
print(f"the GBM with the leaked column would have shown AUROC {leaky:.3f} instead of {base['gbm']['auroc']:.3f}")

# 6. Kumo Tabular, seeded, by label
OV = {"tier": "categorical", "country": "categorical", "label": "categorical"}
xc, yc, xq = T.tables(ctx, qry, FEATS, "label", OV, device=DEVICE)
probs = T.classify(xc, yc, xq, seed=SEED, device=DEVICE)
try:
    probs[1]                                   # by position or as an int: refused
except G.GuardError as error:
    print("positional read refused:", error.result["message"][:90], "...")
p = probs["1"]
kumo = scores(p)

# 7. report
rows = T.frame_sha(qry[FEATS + ["label"]])
T.report(kumo, baseline=base, rows_sha=rows, baseline_rows_sha=rows)
print("\nrolling-origin backtest at one anchor, same rows for every model:")
print(f"  {'':18s} {'AUROC':>7s} {'PR-AUC':>7s} {'lift@10%':>9s}")
for name, s in {"kumo": kumo, **base}.items():
    print(f"  {name:18s} {s['auroc']:7.3f} {s['pr_auc']:7.3f} {s['lift_top_decile']:9.2f}")
print(f"  mean predicted probability {p.mean():.3f} against a query base rate of {y.mean():.3f}")
print("\nwhat this cannot tell you: no coefficients; the probabilities are uncalibrated scores until checked on "
      "held-out context rows; one anchor is one draw, repeat over anchors and seeds before deciding.")

# 8. the post-fit report: out-of-fold scores against baselines, drivers, effects, what the model sees, a monitoring baseline
import json                                                       # noqa: E402
import report as RP                                               # noqa: E402
page = RP.write(None, HERE / "output" / "classification_report.html", query=qry, positive="1",
                time=ctx["anchor"].to_numpy(), budget="quick")         # folds in anchor order: no peeking ahead
head = json.loads(page.read_text().split('id="data-headline">')[1].split("</script>")[0])
print(f"\nreport: output/{page.name}, monitoring baseline output/{page.with_suffix('.profile.json').name}")
print("  " + head["text"])

