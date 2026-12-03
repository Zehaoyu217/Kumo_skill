"""Print what one session delivered: python show.py <arm> <rep> <task> [summary|diagnosis|code|forecast ...]"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from regime import arm_by_session, arm_of  # noqa: E402,F401


def main():
    arm, rep, task = sys.argv[1], int(sys.argv[2]), sys.argv[3]
    parts = sys.argv[4:] or ["summary"]
    rec = None
    for l in (HERE / "results" / "runs.jsonl").read_text().splitlines():
        r = json.loads(l)
        if (arm_of(r), r["rep"], r["task"]) == (arm, rep, task):
            rec = r
    if rec is None:
        sys.exit("no such session")
    print("session", rec["session_id"], "turns", rec["num_turns"], "cost", rec["total_cost_usd"])
    for p in parts:
        if p in ("summary", "diagnosis", "forecast"):
            name = {"summary": "out/summary.txt", "diagnosis": "out/diagnosis.md", "forecast": "out/forecast.csv"}[p]
            print(f"\n#### {name}\n{rec['files'].get(name, '(not written)')}")
        elif p == "code":
            for k, v in (rec.get("code") or {}).items():
                if k.endswith((".py", ".sh")):
                    print(f"\n#### {k}\n{v}")
        elif p == "files":
            print({k: len(v) for k, v in rec["files"].items()}, {k: len(v) for k, v in (rec.get("code") or {}).items()})


if __name__ == "__main__":
    main()
