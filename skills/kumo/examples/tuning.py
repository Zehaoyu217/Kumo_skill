"""Tuning: Kumo Tabular settings on a panel, chosen without touching the query rows.

The steps follow reference/tune.md:
  1. Cut three blocks by time: validation context, validation block (as long as the test block),
     test block. Every choice is made on the validation block; the test block is read once.
  2. Data choices first: how much history goes into the context (here 25, 50 or all quarters).
  3. Model settings second, with the data choices fixed: size and num_estimators.
  4. Compare every setting with the default by the paired per-row difference in squared error;
     move off the default only when the gain is more than 2 standard errors.
  5. Read the test block once, for the pick and for the default.

Run:  python tuning.py        (seconds on Apple MPS once the weights are cached; synthetic data, seed 0)
"""
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "tools"), str(HERE)]

import numpy as np                                    # noqa: E402
import torch                                          # noqa: E402

import _synth as S                                    # noqa: E402
import tabular as T                                   # noqa: E402

DEVICE = "mps" if torch.backends.mps.is_available() else "cpu"
SEED, BLOCK = 0, 16
FEATS = ["line", "quarter", "gdp_growth", "rate_change", "growth_lag1", "growth_lag4"]
OV = {"line": "categorical", "quarter": "categorical"}
DEFAULT = {"size": "large", "num_estimators": 1, "context_quarters": None}

df = S.panel(SEED)
end = df.t.max()
test_from, val_from = end - BLOCK + 1, end - 2 * BLOCK + 1
vctx, vqry = df[df.t < val_from], df[(df.t >= val_from) & (df.t < test_from)]
ctx, qry = df[df.t < test_from], df[df.t >= test_from]
print(f"data: panel seed {SEED}, sha {S.sha16(df)}; device {DEVICE}")
print(f"validation context quarters < {val_from}, validation block {val_from}-{test_from - 1}, "
      f"test block {test_from}-{end} (read once, at the end)")


def errors(c, q, s):
    k = s["context_quarters"]
    c = c if k is None else c[c.t > c.t.max() - k]
    pred = T.regress(*T.tables(c, q, FEATS, "growth", OV, device=DEVICE), size=s["size"],
                     num_estimators=s["num_estimators"], seed=SEED, device=DEVICE).q500.to_numpy()
    return (pred - q.growth.to_numpy()) ** 2


def name(s):
    return f"{s['size']}, {s['num_estimators']} est, {s['context_quarters'] or 'all'} quarters"


def compare(settings, base):
    """Validation RMSE per setting and its paired gain over base in standard errors."""
    e0 = errors(vctx, vqry, base)
    rows = []
    for s in settings:
        e = e0 if s == base else errors(vctx, vqry, s)
        d = e0 - e                                     # positive: s has the lower squared error
        se = d.std(ddof=1) / np.sqrt(len(d)) if s != base else np.nan
        rows.append((s, float(np.sqrt(e.mean())), float(d.mean() / se) if s != base else 0.0))
    for s, r, z in rows:
        print(f"  {name(s):32s} RMSE {r:.4f}   gain over {'itself' if s == base else 'default'}: {z:+.1f} SE")
    winners = [(z, s) for s, r, z in rows if z > 2]
    return max(winners, key=lambda w: w[0])[1] if winners else base


# 2. data choices first
print("\nstep 2, context length (model settings at their defaults):")
data_pick = compare([dict(DEFAULT, context_quarters=k) for k in (25, 50, None)], DEFAULT)

# 3. model settings second
print(f"\nstep 3, size and estimators (context: {data_pick['context_quarters'] or 'all'} quarters):")
grid = [dict(data_pick, size=z, num_estimators=n) for z in ("small", "medium", "large") for n in (1, 4)]
pick = compare(grid, data_pick)
print(f"\npicked: {name(pick)}" + ("  (the default)" if pick == DEFAULT else ""))

# 5. read the test block once
test = {"picked": np.sqrt(errors(ctx, qry, pick).mean())}
test["default"] = test["picked"] if pick == DEFAULT else np.sqrt(errors(ctx, qry, DEFAULT).mean())
print("\ntest block RMSE, read once:")
for k, v in test.items():
    print(f"  {k:8s} {v:.4f}")
print("\nwhy the 2-SE rule: on 10 fresh panels (K1-20), picking the lowest validation RMSE among size and "
      "estimator settings beat the default in 4 seeds, lost in 4, and once lost by half; context length was "
      "the one choice validation made the same way every time.")
