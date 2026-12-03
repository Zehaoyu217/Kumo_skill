"""The errors each session of an arm ran into: the last line of every traceback in its tool results.

    python errors.py <arm> [<arm> ...]
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from regime import arm_by_session, arm_of  # noqa: E402,F401


def main():
    arms = set(sys.argv[1:])
    last = {}
    for l in (HERE / "results" / "runs.jsonl").read_text().splitlines():
        r = json.loads(l)
        last[(arm_of(r), r["rep"], r["task"])] = r
    total = Counter()
    for (arm, rep, task), r in sorted(last.items()):
        if arm not in arms or not r.get("session_id"):
            continue
        hits = list(Path("~/.claude/projects").expanduser().glob(f"*/{r['session_id']}.jsonl"))
        if not hits:
            continue
        found = []
        for line in hits[0].read_text().splitlines():
            try:
                e = json.loads(line)
            except Exception:
                continue
            content = (e.get("message") or {}).get("content")
            for b in content if isinstance(content, list) else []:
                if b.get("type") != "tool_result":
                    continue
                c = b.get("content")
                text = c if isinstance(c, str) else " ".join(str(x.get("text", "")) for x in c or [] if isinstance(x, dict))
                for m in re.finditer(r"Traceback \(most recent call last\):.*?\n(\w[\w.]*(?:Error|Exception)[^\n]*)", text, re.S):
                    found.append(m.group(1)[:230])
        for f in dict.fromkeys(found):
            print(f"{arm} r{rep} {task}: {f}")
            total[re.split(r"[:(]", f)[0]] += 1
    print(dict(total))


if __name__ == "__main__":
    main()
