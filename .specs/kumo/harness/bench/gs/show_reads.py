"""Print the readers' transcriptions compactly, one line per table row, and check their shape.

    python show_reads.py <reads dir> [batch ids...]     # e.g. A01 A02; no ids = every out_*.json
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

COL = re.compile(r"^(3M|6M|9M) \d{4}-\d{2}$|^FY \d{4}$")


def problems(rec):
    out = []
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(rec.get("period_end") or "")):
        out.append(f"period_end {rec.get('period_end')!r}")
    if not rec.get("tables"):
        out.append("no tables")
    for t in rec.get("tables") or []:
        bad = [c for c in t.get("columns", []) if not COL.match(str(c))]
        if bad:
            out.append(f"columns {bad}")
        for r in t.get("rows", []):
            if len(r.get("values", [])) != len(t.get("columns", [])):
                out.append(f"row {r.get('label')!r}: {len(r.get('values', []))} values for {len(t.get('columns', []))} columns")
            if any(v is not None and not isinstance(v, int) for v in r.get("values", [])):
                out.append(f"row {r.get('label')!r}: non-integer value")
    return out


def main():
    d = Path(sys.argv[1])
    ids = sys.argv[2:]
    files = [d / f"out_{i}.json" for i in ids] if ids else sorted(d.glob("out_*.json"))
    quiet = "--problems" in ids
    files = [f for f in files if f.exists()] if not quiet else sorted(d.glob("out_*.json"))
    for f in files:
        try:
            recs = json.loads(f.read_text())
        except Exception as error:  # noqa: BLE001
            print(f"{f.name}: NOT JSON ({error})")
            continue
        print(f"== {f.name}: {len(recs)} filings")
        for rec in recs:
            p = problems(rec)
            if quiet and not p:
                continue
            print(f"{rec.get('key')}  end {rec.get('period_end')}  note: {str(rec.get('note') or '')[:140]}" + (f"  PROBLEMS: {p}" if p else ""))
            if quiet:
                continue
            for t in rec.get("tables") or []:
                print(f"   [{t.get('lines')}] {str(t.get('title'))[:60]} | {', '.join(map(str, t.get('columns', [])))}")
                for r in t.get("rows", []):
                    print(f"      {str(r.get('label'))[:52]:52s} {r.get('values')}")


if __name__ == "__main__":
    main()
