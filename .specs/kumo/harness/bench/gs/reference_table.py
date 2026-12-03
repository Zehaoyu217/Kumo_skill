"""Tables from results/reference.jsonl: every variant by horizon, and paired differences between two variants.

    python reference_table.py                      # the latest record of each variant
    python reference_table.py pair <a> <b>         # per-origin MASE of a minus b, with a paired t over origins
    python reference_table.py guard                # how often the feature_range guard would stop a one-row forecast

The origins' 12-quarter windows overlap (one every four quarters), so the paired t overstates the evidence:
read it as a ranking aid, not a test.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent


def latest():
    out = {}
    for l in (HERE / "results" / "reference.jsonl").read_text().splitlines():
        r = json.loads(l)
        out[(r["variant"], r["seed"], r.get("tag", ""))] = r
    return out


def table():
    rows = sorted(latest().values(), key=lambda r: r.get("mase", 9))
    print("| Variant | Seed | Origins | MASE | 1-4 | 5-8 | 9-12 | MAPE | 1-4 | 5-8 | 9-12 | 80% band holds | Stopped by a guard |")
    print("| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    for r in rows:
        if "mase" not in r:
            print(f"| {r['variant']} | {r['seed']} | 0 of {len(r['origins'])} | - | - | - | - | - | - | - | - | - | {r['n_error']} |")
            continue
        print(f"| {r['variant']} | {r['seed']} | {r['n_ok']} | {r['mase']:.2f} | {r['mase_1-4']:.2f} | {r['mase_5-8']:.2f} | "
              f"{r['mase_9-12']:.2f} | {r['mape']:.0f}% | {r['mape_1-4']:.0f}% | {r['mape_5-8']:.0f}% | {r['mape_9-12']:.0f}% | "
              f"{'%.0f%%' % (100 * r['cover80']) if 'cover80' in r else '-'} | {r['n_error']} |")


def pair(a, b):
    recs = latest()
    pick = lambda name: next(r for (v, s, t), r in recs.items() if v == name)        # noqa: E731
    ra, rb = pick(a), pick(b)
    da = {x["origin"]: x for x in ra["rows"] if "mase" in x}
    db = {x["origin"]: x for x in rb["rows"] if "mase" in x}
    common = [o for o in da if o in db]
    for k in ("mase", "mase_1-4", "mase_5-8", "mase_9-12"):
        d = np.array([da[o][k] - db[o][k] for o in common])
        se = d.std(ddof=1) / np.sqrt(len(d))
        print(f"{k:10s} {a} - {b}: mean {d.mean():+.3f}  se {se:.3f}  t {d.mean() / se:+.2f}  {a} lower in {int((d < 0).sum())} of {len(d)}")
    print("by origin:", " ".join(f"{o}:{da[o]['mase'] - db[o]['mase']:+.2f}" for o in common))


def guard():
    import pandas as pd
    sys.path.insert(0, str(HERE))
    import reference as R
    sys.path.insert(0, str(R.SKILL / "tools"))
    import guards as G
    df = R.load()
    quarters = list(df["quarter"])
    origins = list(range(quarters.index("2008Q4"), len(df) - R.H, 4))
    for name, drivers in (("5 drivers", R.SMALL), ("15 stationary drivers", R.STATIONARY), ("20 drivers with levels", R.STATIONARY + R.LEVELS)):
        stopped, total, worst = 0, 0, []
        for o in origins:
            for h in range(1, R.H + 1):
                ctx, qry = R.change_frames(df, o, h, drivers)
                feats = [c for c in ctx.columns if c not in ("y", "q")]
                res = G.feature_range(ctx[feats], qry[feats], feats)
                total += 1
                stopped += not res["ok"]
                if not res["ok"]:
                    sd = ctx[feats].std()
                    over = ((qry[feats].iloc[0] - ctx[feats].max()).clip(lower=0) + (ctx[feats].min() - qry[feats].iloc[0]).clip(lower=0)) / sd
                    worst.append(float(over.max()))
        w = np.array(worst)
        print(f"{name:26s} one-row change-layout forecasts stopped: {stopped} of {total} ({stopped / total:.0%}); "
              f"largest excess of a stopped query: under 0.5 SD in {np.mean(w < 0.5):.0%}, under 1 SD in {np.mean(w < 1):.0%}, "
              f"over 2 SD in {np.mean(w > 2):.0%}")
        # the one-fit layout: the 12 scenario rows as one query
        stopped = 0
        for o in origins:
            cols = drivers
            res = G.feature_range(df.iloc[:o + 1][cols], df.iloc[o + 1:o + 1 + R.H][cols], cols)
            stopped += not res["ok"]
        print(f"{'':26s} 12-row scenario queries stopped (over 25% of rows outside on a column): {stopped} of {len(origins)}")
        stopped = 0
        for o in origins:
            res = G.feature_range(df.iloc[:o + 1][drivers], df.iloc[o + 1:o + 1 + R.H][drivers], drivers, max_share=0.0)
            stopped += not res["ok"]
        print(f"{'':26s} the same through scenario() (any row outside): {stopped} of {len(origins)}")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "pair":
        pair(sys.argv[2], sys.argv[3])
    elif len(sys.argv) > 1 and sys.argv[1] == "guard":
        guard()
    else:
        table()
