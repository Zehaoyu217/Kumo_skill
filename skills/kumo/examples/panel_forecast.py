"""Panel: revenue growth by business line and quarter, one quarter ahead, then a scenario.

The steps follow reference/explore.md, section Panel:
  1. Shape and target: entities x periods; a level that trends out of the context range is
     extrapolation, so predict growth (the level_target guard says so).
  2. Fix the origin: context = quarters before it, query = the test block; lags of at least the
     horizon so every query row has them.
  3. Baselines on the same rows: line mean, pooled ridge, ridge with the known kink.
  4. Kumo Tabular, all lines pooled in one context, categoricals declared, seeded.
  5. Report Kumo next to the baselines (report() refuses a score without them).
  6. Sign check: shock a driver whose direction you know before quoting any scenario. It passes only
     beyond a placebo band: the same shock with the driver's series shifted in time (time="t"), which
     keeps its persistence; a shuffle band is too narrow for a macro series.
  7. Scenario: base and downside paths for the next quarter, median and 90% band per line.

Run:  python panel_forecast.py        (seconds on Apple MPS once the weights are cached; synthetic data, seed 0)
"""
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "tools"), str(HERE)]

import numpy as np                                    # noqa: E402
import pandas as pd                                   # noqa: E402
import torch                                          # noqa: E402
from sklearn.linear_model import Ridge                # noqa: E402

import _synth as S                                    # noqa: E402
import guards as G                                    # noqa: E402
import tabular as T                                   # noqa: E402

DEVICE = "mps" if torch.backends.mps.is_available() else "cpu"
SEED = 0
FEATS = ["line", "quarter", "gdp_growth", "rate_change", "growth_lag1", "growth_lag4"]
OV = {"line": "categorical", "quarter": "categorical"}          # integer codes declared too

df = S.panel(SEED)
print(f"data: panel seed {SEED}, sha {S.sha16(df)}; {df.line.nunique()} lines x {df.t.nunique()} quarters; "
      f"device {DEVICE}")

# 1-2. origin and the target
origin = df.t.max() - 15                                         # the last 16 quarters are the test block
ctx, qry = df[df.t < origin], df[df.t >= origin]
print(f"context {len(ctx)} rows (quarters < {origin}), query {len(qry)} rows (quarters {origin}-{df.t.max()})")
try:
    T.regress(*T.tables(ctx, qry, FEATS, "revenue", OV, device=DEVICE), y_reference=qry.revenue, device=DEVICE)
except G.GuardError as error:
    print("level target refused:", error.result["message"][:110], "...")
print("growth target:", G.level_target(ctx.growth, qry.growth)["ok"] and "inside the context range, ok")


# 3. baselines on the same rows
def design(frame, kink):
    X = pd.get_dummies(frame[["line"]], dtype=float)
    X[["gdp_growth", "rate_change", "growth_lag1", "growth_lag4"]] = frame[
        ["gdp_growth", "rate_change", "growth_lag1", "growth_lag4"]].to_numpy()
    if kink:
        X["gdp_below_zero"] = np.minimum(frame.gdp_growth.to_numpy(), 0.0)
    return X


def rmse(a, b):
    return float(np.sqrt(np.mean((np.asarray(a) - np.asarray(b)) ** 2)))


y = qry.growth.to_numpy()
base = {"line_mean": rmse(qry.line.map(ctx.groupby("line").growth.mean()), y)}
for name, kink in (("ridge", False), ("ridge_with_kink", True)):
    r = Ridge(alpha=1e-4).fit(design(ctx, kink), ctx.growth)
    base[name] = rmse(r.predict(design(qry, kink)), y)

# 4. Kumo Tabular, pooled
xc, yc, xq = T.tables(ctx, qry, FEATS, "growth", OV, device=DEVICE)
q = T.regress(xc, yc, xq, seed=SEED, device=DEVICE, y_reference=qry.growth)
kumo = {"rmse": rmse(q.q500, y),
        "coverage_90": float(np.mean((q.q050 <= y) & (y <= q.q950))),
        "coverage_50": float(np.mean((q.q250 <= y) & (y <= q.q750)))}

# 5. report next to the baselines, on the same rows
rows = T.frame_sha(qry[FEATS + ["growth"]])
out = T.report(kumo, baseline=base, rows_sha=rows, baseline_rows_sha=rows)
print("\nbacktest, RMSE of quarterly log growth on the test block:")
for k, v in {"kumo (q500)": kumo["rmse"], **base}.items():
    print(f"  {k:18s} {v:.4f}")
print(f"  kumo 90% band covered {kumo['coverage_90']:.0%}, 50% band {kumo['coverage_50']:.0%}")

# 6-7. sign check, then the scenario, both on all history as context
last = df[df.t == df.t.max()].set_index("line")
lag4 = df[df.t == df.t.max() - 3].set_index("line").growth


def next_quarter(gdp, rate):
    return pd.DataFrame({"line": last.index, "quarter": last.quarter % 4 + 1, "gdp_growth": gdp,
                         "rate_change": rate, "growth_lag1": last.growth.to_numpy(),
                         "growth_lag4": lag4.reindex(last.index).to_numpy()})


paths = {"base": next_quarter(0.005, 0.0), "downside": next_quarter(-0.012, 0.003)}
for col in ("gdp_growth", "rate_change"):                       # where do the scenario values sit?
    lo, hi = df[col].min(), df[col].max()
    vals = ", ".join(f"{n} {p[col].iloc[0]:+.3f} ({'inside' if lo <= p[col].iloc[0] <= hi else 'OUTSIDE'})"
                     for n, p in paths.items())
    print(f"scenario {col}: {vals} the history, which spans {lo:+.3f} to {hi:+.3f}")
check = T.sign_check(df, paths["base"], FEATS, "growth", driver="gdp_growth", shock=0.01, expected_sign=1,
                     overrides=OV, group="line", time="t", seed=SEED, device=DEVICE)
print(f"\nsign check: +1pp GDP growth moved the median up in {check['share']:.0%} of lines "
      f"(mean {check['mean_delta']:+.4f}); placebo band {check['placebo_band'][0]:+.4f} to "
      f"{check['placebo_band'][1]:+.4f} ({check['placebo_n']} time shifts), p {check['p_placebo']:.2f}; ok={check['ok']}")
res = T.scenario(df, paths, FEATS, "growth", overrides=OV, seed=SEED, device=DEVICE)
table = pd.DataFrame({f"{n}_{c}": res[n][f"q{c}"].to_numpy() for n in paths for c in ("050", "500", "950")},
                     index=last.index)
print("\nnext quarter log growth by line (median and 90% band):")
print(table.round(4).to_string())
gap = (res["downside"].q500 - res["base"].q500).to_numpy()
print(f"downside minus base, median: mean {gap.mean():+.4f}, below zero for {np.mean(gap < 0):.0%} of lines")
print("\nwhat this cannot tell you: no fitted coefficients or elasticities, no sign constraints; the bands are "
      "the model's quantiles, checked above on one test block only.")
