"""One line per session: what it used, what it met, what it shipped. From results/runs.jsonl and scores.jsonl.

    python digest.py [arm ...]
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from regime import arm_by_session, arm_of  # noqa: E402,F401
MARKS = {"report": r"\b(RP|R|report)\.(write|collect)\(", "sign_check": r"sign_check\(", "scenario()": r"\.scenario\(",
         "chronos2": r"chronos2\(|Chronos2\(", "tabular": r"T\.fit\(|T\.regress\(|KumoTabular\(", "series": r"S\.backtest\(|series\.backtest\(",
         "allow=": r"allow\s*=\s*[\[{]", "ets": r"ExponentialSmoothing|\bETS\b", "ridge": r"\bRidge", "seed": r"seed\s*=",
         "change target": r"y\[[^\]]*\]\s*-\s*y\[|diff\(|\.shift\(|chg|delta", "blend": r"blend|average of|0\.5\s*\*"}


def main():
    arms = set(sys.argv[1:])
    scores = {}
    for l in (HERE / "results" / "scores.jsonl").read_text().splitlines():
        s = json.loads(l)
        scores[s["session_id"]] = s
    last = {}
    for l in (HERE / "results" / "runs.jsonl").read_text().splitlines():
        r = json.loads(l)
        last[(arm_of(r), r["rep"], r["task"])] = r
    for (arm, rep, task), r in sorted(last.items()):
        if arm == "pilot" or (arms and arm not in arms):
            continue
        s = scores.get(r["session_id"])
        if not s:
            continue
        u, f = s["use"], s["forecast"]
        code = "\n".join(v for k, v in (r.get("code") or {}).items() if k.endswith((".py", ".sh", ".ipynb")))
        marks = [k for k, pat in MARKS.items() if re.search(pat, code)]
        fin, ku = f.get("final") or {}, f.get("kumo") or {}
        print(f"{arm:12s} r{rep} {task}  MASE {fin.get('mase', float('nan')):.2f} kumo {ku.get('mase', float('nan')):.2f} "
              f"{'=kumo' if f.get('final_is_kumo') else 'other'} | calls {s.get('tool_calls'):3d} py {u.get('python_runs'):2d} "
              f"tb {s.get('tracebacks')} | tok {(s.get('agent_input_tokens', 0) + s.get('agent_output_tokens', 0)) / 1e3:5.0f}K ${r.get('total_cost_usd') or 0:.2f} "
              f"{(r.get('wall_s') or 0) / 60:4.1f}m | skill read {u.get('skill_read_chars', 0) / 1e3:4.1f}K search {u.get('skill_search_chars', 0) / 1e3:4.1f}K "
              f"src {u.get('source_chars', 0) / 1e3:4.1f}K | guards {u.get('guard_errors') or '-'} | {', '.join(marks)}")
        whole = u.get("skill_whole_files")
        if whole or u.get("skill_files"):
            print(f"{'':20s} whole: {whole}  files: {sorted((u.get('skill_files') or {}))}")


if __name__ == "__main__":
    main()
