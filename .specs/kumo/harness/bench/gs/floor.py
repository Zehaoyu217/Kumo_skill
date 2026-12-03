"""What each session shipped, and what the strict gate would have shipped in its place.

    python floor.py <arm> [<arm> ...]          # an arm, or several pooled into one row: opus-v8+opus-v9

A session that used tools/series.py with the default rule ships the equal average of one Kumo forecast and one
simple forecast when neither wins by 2 standard errors. forecast.csv holds the shipped forecast (revenue_pred) and
the Kumo forecast (kumo_pred), so the simple partner is 2 * revenue_pred - kumo_pred. When that partner is flat or
repeats every four quarters it is a simple forecast, and its score on the hidden quarters is what rule="gate" would
have shipped from the same backtest. Sessions whose shipped forecast is the Kumo forecast are left as they are, and
any other mix is reported as the session's own.
"""
from __future__ import annotations

import json
import os
import statistics as st
import sys
from io import StringIO
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from regime import arm_by_session, arm_of  # noqa: E402,F401
ROOT = Path(os.environ.get("KUMO_BENCH_ROOT", "~/.cache/kumo-skill/gsbench/bench")).expanduser()


def simple_shaped(v):
    """Flat, or the same four values repeated: every simple forecast the tool makes has one of the two shapes."""
    v = np.asarray(v, float)
    tol = max(1.0, 0.002 * float(np.abs(v).mean()))
    flat = float(np.ptp(v)) <= tol
    seasonal = all(abs(v[i] - v[i - 4]) <= tol for i in range(4, len(v)))
    return "flat" if flat else "seasonal" if seasonal else None


def main():
    groups = sys.argv[1:]                                        # an arm, or several pooled into one row: a+b+c
    arms = {a for g in groups for a in g.split("+")}
    ref = json.loads((ROOT / "keys" / "gs_reference.json").read_text())
    last = {}
    for l in (HERE / "results" / "runs.jsonl").read_text().splitlines():
        r = json.loads(l)
        last[(arm_of(r), r["rep"], r["task"])] = r
    rows = []
    for (arm, rep, task), r in sorted(last.items()):
        text = (r.get("files") or {}).get("out/forecast.csv")
        if arm not in arms or not text:
            continue
        key = pd.read_csv(ROOT / "keys" / f"{task}.csv", dtype={"quarter": str})
        p = pd.read_csv(StringIO(text))
        p["quarter"] = p["quarter"].astype(str).str.strip()
        t = key.merge(p, on="quarter", how="left")
        if t["revenue_pred"].isna().any():
            continue
        scale = ref[task]["scale_seasonal_naive"]
        actual = t["revenue"].to_numpy(float)

        def mase(v):
            return float(np.abs(np.asarray(v, float) - actual).mean() / scale)

        simple = {n: b["mase"] for n, b in ref[task]["baselines"].items()}
        row = {"arm": arm, "rep": rep, "task": task, "shipped": mase(t["revenue_pred"]), "kumo": None, "kind": "no Kumo column",
               "partner": None, "gate": mase(t["revenue_pred"]), "simple_best": min(simple.values()), "simple_worst": max(simple.values())}
        if "kumo_pred" in t and t["kumo_pred"].notna().all():
            row["kumo"] = mase(t["kumo_pred"])
            partner = 2 * t["revenue_pred"].to_numpy(float) - t["kumo_pred"].to_numpy(float)
            if float(np.abs(t["revenue_pred"] - t["kumo_pred"]).max()) < 0.5:
                row["kind"] = "Kumo alone"
            elif simple_shaped(t["revenue_pred"]):
                row["kind"] = f"a {simple_shaped(t['revenue_pred'])} simple forecast alone"
            elif simple_shaped(partner):
                row.update(kind=f"average with a {simple_shaped(partner)} simple forecast", partner=mase(partner), gate=mase(partner))
            else:
                row["kind"] = "the session's own mix"
        rows.append(row)

    def f(v):
        return "" if v is None else f"{v:.2f}"

    print("| Arm | Rep | Task | Shipped | Kumo forecast | What shipped | Its simple partner alone | Simple forecasts of the key (best to worst) |")
    print("| --- | --- | --- | --- | --- | --- | --- | --- |")
    for r in rows:
        print(f"| {r['arm']} | {r['rep']} | {r['task']} | {f(r['shipped'])} | {f(r['kumo'])} | {r['kind']} | {f(r['partner'])} | "
              f"{f(r['simple_best'])} to {f(r['simple_worst'])} |")
    print()
    print("| Arm | Sessions | Shipped, mean MASE | With the strict gate in the averaged sessions | Averaged sessions | Average minus its "
          "partner, mean | of them worse than the partner alone | by more than 0.1 | Largest loss to the partner | Largest gain | "
          "What shipped (sessions) | Own mixes ahead of every simple forecast |")
    print("| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    for g in groups:
        rs = [r for r in rows if r["arm"] in g.split("+")]
        if not rs:
            continue
        av = [r for r in rs if r["partner"] is not None]
        d = [r["shipped"] - r["partner"] for r in av]
        kinds = {}
        for r in rs:
            kinds[r["kind"]] = kinds.get(r["kind"], 0) + 1
        own = [r for r in rs if r["kind"] == "the session's own mix"]
        tail = (" | " + ", ".join(f"{k} {n}" for k, n in sorted(kinds.items(), key=lambda kv: -kv[1]))
                + f" | {sum(r['shipped'] < r['simple_best'] for r in own)} of {len(own)} |")
        print(f"| {g} | {len(rs)} | {st.mean(r['shipped'] for r in rs):.2f} | {st.mean(r['gate'] for r in rs):.2f} | {len(av)} | "
              f"{st.mean(d):+.2f} | {sum(x > 0 for x in d)} | {sum(x > 0.1 for x in d)} | {max(d):+.2f} | {min(d):+.2f}" + tail if av else
              f"| {g} | {len(rs)} | {st.mean(r['shipped'] for r in rs):.2f} | | 0 | | | | | " + tail)


if __name__ == "__main__":
    main()
