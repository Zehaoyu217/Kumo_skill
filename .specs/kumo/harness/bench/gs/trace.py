"""Print one session's steps: each tool call (trimmed) with the size of what came back.

    python trace.py <session id> [--full N]      # N = characters of each command and result to show
"""
from __future__ import annotations

import json
import sys
from pathlib import Path


def main():
    sid = sys.argv[1]
    width = int(sys.argv[sys.argv.index("--full") + 1]) if "--full" in sys.argv else 260
    path = next(Path("~/.claude/projects").expanduser().glob(f"*/{sid}.jsonl"))
    calls, n = {}, 0
    for line in path.read_text().splitlines():
        try:
            e = json.loads(line)
        except Exception:
            continue
        msg = e.get("message") or {}
        content = msg.get("content") if isinstance(msg.get("content"), list) else []
        for b in content:
            if b.get("type") == "text" and e.get("type") == "assistant" and b.get("text", "").strip():
                print(f"   say: {b['text'].strip()[:width]!r}")
            if b.get("type") == "tool_use":
                n += 1
                inp = b.get("input") or {}
                arg = inp.get("command") or inp.get("file_path") or inp.get("pattern") or inp.get("skill") or json.dumps(inp)
                extra = {k: v for k, v in inp.items() if k in ("offset", "limit", "path", "glob", "output_mode")}
                calls[b["id"]] = n
                print(f"{n:3d} {b['name']:6s} {str(arg)[:width]!r} {extra or ''}")
            elif b.get("type") == "tool_result":
                c = b.get("content")
                text = c if isinstance(c, str) else " ".join(str(x.get("text", "")) for x in c or [] if isinstance(x, dict))
                flag = " ERROR" if b.get("is_error") else ""
                print(f"       -> {len(text):6d} chars{flag}: {text[:width // 2]!r}")
        if e.get("type") == "user" and isinstance(msg.get("content"), str) and n:
            print(f"   injected user text: {len(msg['content'])} chars: {msg['content'][:120]!r}")


if __name__ == "__main__":
    main()
