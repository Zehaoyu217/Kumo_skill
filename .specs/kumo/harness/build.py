"""Compile skills/kumo/SKILL.md and reference/*.md from .specs/kumo/src/ using the claim statuses.

python build.py            # write the skill files, print what was kept, moved and dropped

Source line markup (at the end of an instruction line):
  [claim: a, b]            keep when every claim is verified
  [claim: a=refuted]       keep when claim a is refuted (the line states the refutation)
  [claim: a=mixed]         keep when claim a is mixed (the line states the narrowed scope)
  [claim: a=untested]      keep when claim a is untested (the line says the measurement did not settle it)
  [doc: source]            upstream documentation, untested: moved under that heading
A line whose claims are not at the expected status is dropped and reported. Headings, blank lines,
table header/separator rows and fenced code are copied as they are. Code blocks must follow a line
that carries a citation; lint.py enforces that.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kb  # noqa: E402

SRC = kb.SPECS / "src"
CITE = re.compile(r"\[claim: ([^\]]+)\]\s*$")
DOC = re.compile(r"\[doc: ([^\]]+)\]\s*$")
UPSTREAM = "## Upstream documentation, untested"


def parse_cite(text: str) -> list[tuple[str, str]]:
    out = []
    for part in text.split(","):
        part = part.strip()
        cid, _, want = part.partition("=")
        out.append((cid.strip(), (want or "verified").strip()))
    return out


def structural(line: str) -> bool:
    s = line.strip()
    return (not s or s.startswith("#") or s.startswith("<!--") or re.fullmatch(r"\|?[\s:|-]+\|?", s) is not None
            or s.startswith("---") or s.startswith("name:") or s.startswith("description:"))


def drop_empty_headings(lines: list[str]) -> list[str]:
    """A heading whose lines were all dropped or moved to the upstream section goes too: the next thing after
    it is a heading of its own level or higher, or the end (round 8: reference/report.md kept an empty Cost)."""
    out = list(lines)
    changed = True
    while changed:
        changed = False
        fenced, lev = False, []
        for s in out:                                   # a "# comment" inside a code block is not a heading
            if s.strip().startswith("```"):
                fenced = not fenced
                lev.append(0)
            else:
                lev.append(len(s) - len(s.lstrip("#")) if s.startswith("#") and not fenced else 0)
        for i, s in enumerate(out):
            if not lev[i]:
                continue
            j = next((k for k in range(i + 1, len(out)) if out[k].strip()), None)
            if j is None or (lev[j] and lev[j] <= lev[i]):
                del out[i]
                changed = True
                break
    return out


def compile_file(src: Path, claims: dict) -> tuple[str, dict]:
    kept, moved, dropped, missing = [], [], [], set()
    out, upstream = [], []
    in_code, code_ok = False, True
    lines = src.read_text().splitlines()
    for i, line in enumerate(lines):
        if line.strip().startswith("```"):
            in_code = not in_code
            if code_ok:
                out.append(line)
            continue
        if in_code:
            if code_ok:
                out.append(line)
            continue
        if line.strip() == UPSTREAM:            # the builder writes this heading itself, once, at the end
            continue
        if structural(line) or (line.lstrip().startswith("|") and i + 1 < len(lines)
                                and re.fullmatch(r"\|?[\s:|-]+\|?", lines[i + 1].strip() or "x")):
            out.append(line)
            continue
        m, d = CITE.search(line), DOC.search(line)
        if d:
            upstream.append(line)
            moved.append(line.strip()[:80])
            code_ok = True
            continue
        if not m:
            dropped.append(("uncited", line.strip()[:80]))
            code_ok = False
            continue
        cites = parse_cite(m.group(1))
        bad = []
        for cid, want in cites:
            if cid not in claims:
                missing.add(cid)
                bad.append(f"{cid}: unknown")
            elif claims[cid].get("status") != want:
                bad.append(f"{cid}: is {claims[cid].get('status')}, line needs {want}")
        if bad:
            dropped.append(("; ".join(bad), line.strip()[:80]))
            code_ok = False
            continue
        out.append(line)
        kept.append(line.strip()[:80])
        code_ok = True
    out = drop_empty_headings(out)
    if upstream:
        out += ["", UPSTREAM, "",
                "Not verified here: stated by Nvidia, a paper or the brief, or measured without a clear verdict."
                " Use only where it changes what you do."
                " [claim: ops-macos-install]", ""] + upstream
    return "\n".join(out).rstrip() + "\n", {"kept": kept, "moved": moved, "dropped": dropped, "missing": sorted(missing)}


def main():
    claims = kb.load_claims()
    report = {}
    targets = {SRC / "SKILL.src.md": kb.SKILL / "SKILL.md"}
    for p in sorted((SRC / "reference").glob("*.md")):
        targets[p] = kb.SKILL / "reference" / p.name
    for src, dst in targets.items():
        text, rep = compile_file(src, claims)
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_text(text)
        report[dst.relative_to(kb.REPO)] = rep
    total_drop = 0
    for dst, rep in report.items():
        print(f"{dst}: kept {len(rep['kept'])}, upstream {len(rep['moved'])}, dropped {len(rep['dropped'])}")
        for why, line in rep["dropped"]:
            print(f"    dropped [{why}] {line}")
        for cid in rep["missing"]:
            print(f"    UNKNOWN CLAIM {cid}")
        total_drop += len(rep["dropped"])
    print(f"== {len(report)} files built, {total_drop} lines dropped ==")
    import manual                      # the HTML manual and examples/output from the files just built
    manual.main()


if __name__ == "__main__":
    main()
