"""Mean of every numeric metric per arm for one experiment's latest records, with paired differences on request.

    python arm_means.py K1-45                       # arms x metrics (latest spec hash, full pass preferred)
    python arm_means.py K1-45 pair kumo_change kumo_level [metric]
    python arm_means.py K1-46 dist excess_over_default       # min, median, max of one metric per arm

A reading aid for writing skill lines from the records; verdicts are promote.py's alone.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kb  # noqa: E402


def records(exp):
    spec = kb.load_specs()[exp]
    recs = [r for r in kb.load_records(exp) if r.get("spec_sha") == spec["_sha"] and r.get("status") == "ok"]
    full = [r for r in recs if r.get("pass") == "full"]
    return full or recs


def main():
    exp = sys.argv[1]
    recs = records(exp)
    arms = {}
    for r in recs:
        arms.setdefault(r["arm"]["name"], {})[json.dumps(r["cell"], sort_keys=True)] = r["metrics"]
    if len(sys.argv) > 2 and sys.argv[2] == "pair":
        a, b = sys.argv[3], sys.argv[4]
        metric = sys.argv[5] if len(sys.argv) > 5 else "mase"
        cells = [c for c in arms[a] if c in arms[b]]
        d = np.array([arms[a][c][metric] - arms[b][c][metric] for c in cells])
        print(f"{metric}: {a} - {b}: mean {d.mean():+.3f}, se {d.std(ddof=1) / np.sqrt(len(d)):.3f}, {a} lower in {int((d < 0).sum())} of {len(d)}")
        return
    if len(sys.argv) > 2 and sys.argv[2] == "dist":
        metric = sys.argv[3]
        for name, cells in arms.items():
            v = np.array([c[metric] for c in cells.values() if isinstance(c.get(metric), (int, float))])
            if len(v):
                print(f"{name:18s} {metric}: min {v.min():+.3f}  median {np.median(v):+.3f}  max {v.max():+.3f}  above 0.1 in {int((v > 0.1).sum())} of {len(v)}")
        return
    keys = sorted({k for m in arms.values() for c in m.values() for k, v in c.items() if isinstance(v, (int, float)) and not isinstance(v, bool)})
    for name, cells in arms.items():
        vals = {k: [c[k] for c in cells.values() if isinstance(c.get(k), (int, float))] for k in keys}
        print(f"{name:18s} n={len(cells):2d}  " + "  ".join(f"{k} {np.mean(v):.3g}" for k, v in vals.items() if v and k != "seconds"))
        strs = {k for c in cells.values() for k, v in c.items() if isinstance(v, str)}
        for k in sorted(strs):
            from collections import Counter
            print(f"{'':24s}{k}: {dict(Counter(c.get(k) for c in cells.values()))}")


if __name__ == "__main__":
    main()
