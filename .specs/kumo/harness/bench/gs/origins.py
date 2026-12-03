"""Did the averaged forecast lose to its simple partner where the session's backtest had few origins?

    python origins.py <arm> [<arm> ...]

For every session that shipped the equal average of a Kumo forecast and a simple forecast (see floor.py): the number
of rolling origins and the periods of history in the tools/series.py backtest it shipped from (the last
"Backtest: N periods of history, ... K rolling origins" line the tool printed in the session), next to the
difference in hidden MASE between the shipped average and its simple partner alone.
"""
from __future__ import annotations

import json
import os
import re
import statistics as st
import sys
from io import StringIO
from pathlib import Path

import numpy as np
import pandas as pd

from floor import simple_shaped

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from regime import arm_by_session, arm_of  # noqa: E402,F401
ROOT = Path(os.environ.get("KUMO_BENCH_ROOT", "~/.cache/kumo-skill/gsbench/bench")).expanduser()
LINE = re.compile(r"Backtest: (\d+) periods of history, (\d+) steps ahead, (\d+) rolling origins")


def backtests(session_id):
    """Every (history, horizon, origins) the tool printed in the session, in order."""
    hits = list(Path("~/.claude/projects").expanduser().glob(f"*/{session_id}.jsonl"))
    found = []
    for line in hits[0].read_text().splitlines() if hits else []:
        try:
            e = json.loads(line)
        except Exception:  # noqa: BLE001
            continue
        content = (e.get("message") or {}).get("content")
        for b in content if isinstance(content, list) else []:
            if b.get("type") != "tool_result":
                continue
            c = b.get("content")
            text = c if isinstance(c, str) else " ".join(str(x.get("text", "")) for x in c or [] if isinstance(x, dict))
            found += [tuple(int(v) for v in m) for m in LINE.findall(text)]
    return found


def main():
    arms = sys.argv[1:]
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
        if t["revenue_pred"].isna().any() or "kumo_pred" not in t or t["kumo_pred"].isna().any():
            continue
        partner = 2 * t["revenue_pred"].to_numpy(float) - t["kumo_pred"].to_numpy(float)
        if float(np.abs(t["revenue_pred"] - t["kumo_pred"]).max()) < 0.5 or not simple_shaped(partner):
            continue
        scale, actual = ref[task]["scale_seasonal_naive"], t["revenue"].to_numpy(float)
        mase = lambda v: float(np.abs(np.asarray(v, float) - actual).mean() / scale)   # noqa: E731
        bts = [b for b in backtests(r["session_id"]) if b[1] == 12]
        hist, _, k = bts[-1] if bts else (None, None, None)
        rows.append({"arm": arm, "rep": rep, "task": task, "history": hist, "origins": k,
                     "excess": mase(t["revenue_pred"]) - mase(partner)})
    print("| Arm | Rep | Task | History (periods) | Backtest origins | Average minus its simple partner, hidden MASE |")
    print("| --- | --- | --- | --- | --- | --- |")
    for r in rows:
        print(f"| {r['arm']} | {r['rep']} | {r['task']} | {r['history'] or ''} | {r['origins'] or ''} | {r['excess']:+.2f} |")
    print()
    print("| Backtest origins | Averaged sessions | Mean difference | Worse by more than 0.1 | Largest loss | Largest gain |")
    print("| --- | --- | --- | --- | --- | --- |")
    for name, pick in (("under 6", lambda k: k is not None and k < 6), ("6 to 8", lambda k: k is not None and 6 <= k <= 8),
                       ("more than 8", lambda k: k is not None and k > 8), ("not printed", lambda k: k is None)):
        d = [r["excess"] for r in rows if pick(r["origins"])]
        if d:
            print(f"| {name} | {len(d)} | {st.mean(d):+.2f} | {sum(x > 0.1 for x in d)} | {max(d):+.2f} | {min(d):+.2f} |")


if __name__ == "__main__":
    main()
