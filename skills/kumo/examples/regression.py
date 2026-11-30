"""Regression on a cross-section: claim severity, with intervals and exceedance probabilities.

The steps follow reference/explore.md, section Regression:
  1. Look at the target: a skewed amount is modelled on the log scale, mapped back at the end.
  2. Declare the categorical columns; check the query targets sit inside the context range
     (the level_target guard; a backtest passes the known targets, a forecast the latest values).
  3. Baselines on the same rows: the context mean, a ridge on one-hot features, gradient boosting.
  4. Kumo Tabular regression: 999 quantiles per row; the median is the point forecast.
  5. Check the bands: share of outcomes inside q050-q950 and q250-q750.
  6. Use the quantiles as a distribution: the probability of exceeding a threshold per row.
     Local slopes of the median: tabular.gradients on the one-estimator fit, mapped back through the
     recipe (FlipSign signs, Standardize scale), so their signs can be read.
  7. Write the post-fit report (tools/report.py) on the fit the wrapper left in fitted.LAST.

Run:  python regression.py        (seconds on Apple MPS once the weights are cached; synthetic data, seed 0)
"""
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "tools"), str(HERE)]

import numpy as np                                                # noqa: E402
import pandas as pd                                               # noqa: E402
import torch                                                      # noqa: E402
from sklearn.ensemble import HistGradientBoostingRegressor        # noqa: E402
from sklearn.linear_model import Ridge                            # noqa: E402

import _synth as S                                                # noqa: E402
import tabular as T                                               # noqa: E402

DEVICE = "mps" if torch.backends.mps.is_available() else "cpu"
SEED = 0
df = S.severity(SEED)
print(f"data: severity seed {SEED}, sha {S.sha16(df)}; {len(df)} rows; device {DEVICE}")

# 1. the target
amount = np.exp(df.log_severity)
print(f"severity: median {amount.median():,.0f}, mean {amount.mean():,.0f}, 99th pct {amount.quantile(.99):,.0f} "
      f"(skewed: model log_severity)")

# 2. split, categoricals, range check
order = np.random.default_rng(SEED).permutation(len(df))
ctx, qry = df.iloc[order[:2000]], df.iloc[order[2000:]]
FEATS = ["age", "vehicle_value", "prior_claims", "region", "channel"]
OV = {"region": "categorical", "channel": "categorical"}
y = qry.log_severity.to_numpy()


def rmse(a):
    return float(np.sqrt(np.mean((np.asarray(a) - y) ** 2)))


# 3. baselines on the same rows
X = lambda f: pd.get_dummies(f[FEATS], columns=["region", "channel"], dtype=float).assign(  # noqa: E731
    vehicle_value=np.log(f.vehicle_value))
gb = lambda f: f[FEATS].assign(region=f.region.astype("category").cat.codes,               # noqa: E731
                                channel=f.channel.astype("category").cat.codes)
base = {"context_mean": rmse(np.full(len(qry), ctx.log_severity.mean())),
        "ridge": rmse(Ridge(alpha=1.0).fit(X(ctx), ctx.log_severity).predict(X(qry))),
        "gbm": rmse(HistGradientBoostingRegressor(random_state=SEED).fit(gb(ctx), ctx.log_severity).predict(gb(qry)))}

# 4. Kumo Tabular
xc, yc, xq = T.tables(ctx, qry, FEATS, "log_severity", OV, device=DEVICE)
q = T.regress(xc, yc, xq, seed=SEED, device=DEVICE, y_reference=y)
kumo = {"rmse": rmse(q.q500)}

# 5. bands
kumo["coverage_90"] = float(np.mean((q.q050 <= y) & (y <= q.q950)))
kumo["coverage_50"] = float(np.mean((q.q250 <= y) & (y <= q.q750)))
rows = T.frame_sha(qry[FEATS + ["log_severity"]])
T.report(kumo, baseline=base, rows_sha=rows, baseline_rows_sha=rows)
print("\nRMSE of log severity on 1,000 held-out rows:")
for k, v in {"kumo (q500)": kumo["rmse"], **base}.items():
    print(f"  {k:14s} {v:.4f}")
print(f"  kumo 90% band covered {kumo['coverage_90']:.0%}, 50% band {kumo['coverage_50']:.0%}")
wide = qry.prior_claims.to_numpy() > 1
width = (q.q950 - q.q050).to_numpy()
print(f"  band width: {width[wide].mean():.3f} for repeat claimants against {width[~wide].mean():.3f} for the rest "
      "(the noise is wider for them by construction)")

# 6. exceedance probabilities from the quantiles
threshold = float(np.quantile(ctx.log_severity, 0.9))
qcols = [c for c in q.columns if c.startswith("q") and c[1:].isdigit()]
p_exceed = (q[qcols].to_numpy() > threshold).mean(axis=1)
print(f"\nP(severity > {np.exp(threshold):,.0f}): mean predicted {p_exceed.mean():.3f}, observed {np.mean(y > threshold):.3f}")
for lo, hi in ((0, .1), (.1, .3), (.3, 1.01)):
    sel = (p_exceed >= lo) & (p_exceed < hi)
    if sel.any():
        print(f"  rows with predicted {lo:.0%}-{min(hi, 1):.0%}: {sel.sum():4d}, observed rate {np.mean(y[sel] > threshold):.3f}")
import fitted as FT                                               # noqa: E402
rows40 = qry.iloc[:40].reset_index(drop=True)
g = T.gradients(FT.LAST, rows40)
print("\nlocal slope of the median (log severity per unit), 40 held-out rows: "
      + ", ".join(f"{c} {g[c].mean():+.3g}" for c in g.columns if c not in g.attrs["discrete"])
      + (f"; the explainer's own sign was reversed for {', '.join(g.attrs['flipped'])}" if g.attrs["flipped"] else ""))
for c in g.attrs["discrete"]:                    # a count: its slope is not a gradient, take one whole step
    med = lambda r: FT.LAST.predict(r, check=False)["q500"].to_numpy()  # noqa: E731
    step = med(rows40.assign(**{c: rows40[c] + 1})) - med(rows40)
    print(f"  {c} takes {ctx[c].nunique()} values, so no gradient: one more {c} moves the median by {step.mean():+.3f} on average")
print("\nwhat this cannot tell you: no coefficients; the slopes above describe the fitted surface at these rows, "
      "not a causal effect, and say nothing beyond the context's range; check a driver's direction with "
      "sign_check (its placebo band); the quantiles are checked here on one split.")

# 7. the post-fit report: out-of-fold scores against baselines, drivers, effects, what the model sees, a monitoring baseline
import json                                                       # noqa: E402
import report as RP                                               # noqa: E402
page = RP.write(None, HERE / "output" / "regression_report.html", query=qry, budget="quick")
head = json.loads(page.read_text().split('id="data-headline">')[1].split("</script>")[0])
print(f"\nreport: output/{page.name}, monitoring baseline output/{page.with_suffix('.profile.json').name}")
print("  " + head["text"])

