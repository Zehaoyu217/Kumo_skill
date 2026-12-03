"""The built skill's size and how well its own search instruction serves it.

    python footprint.py [skill dir] [--cut 300]

SKILL.md tells an agent to search with `grep -rn -i "<word>" SKILL.md reference/ | cut -c1-300`. This prints, per
file: characters, an estimate of tokens (characters / 4), lines, and how many lines that search would cut short
(prefix "path:line:" included); then the claims cited on more than one page, and sentences that appear on more
than one page word for word. Reads only; writes nothing.
"""
from __future__ import annotations

import re
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    skill = Path(args[0]) if args else HERE.parents[2] / "skills" / "kumo"
    cut = int(sys.argv[sys.argv.index("--cut") + 1]) if "--cut" in sys.argv else 300
    pages = [skill / "SKILL.md", *sorted((skill / "reference").glob("*.md"))]
    total = cut_lines = cut_chars = 0
    claims, sentences = defaultdict(set), defaultdict(set)
    print(f"{'file':28s} {'chars':>7s} {'~tokens':>8s} {'lines':>6s} {'cut at ' + str(cut):>11s} {'chars lost':>11s} {'claim tag lost':>15s}")
    for p in pages:
        text = p.read_text()
        rel = str(p.relative_to(skill))
        lines = text.split("\n")
        n_cut = lost = tag_lost = 0
        for i, s in enumerate(lines, 1):
            shown = cut - len(f"{rel}:{i}:")
            if len(s) > shown:
                n_cut += 1
                lost += len(s) - shown
                tag_lost += "[claim:" in s[shown:] or "[doc:" in s[shown:]
            for c in re.findall(r"\[claim: ([^\]]+)\]", s):
                for one in c.split(","):
                    claims[one.strip().split("=")[0]].add(rel)
            for sent in re.split(r"(?<=[.;:]) ", re.sub(r"\[(?:claim|doc):[^\]]*\]", "", s)):
                key = re.sub(r"\W+", " ", sent.lower()).strip()
                if len(key) > 60:
                    sentences[key].add(rel)
        total += len(text)
        cut_lines += n_cut
        cut_chars += lost
        print(f"{rel:28s} {len(text):7d} {len(text) // 4:8d} {len(lines):6d} {n_cut:11d} {lost:11d} {tag_lost:15d}")
    print(f"{'pages total':28s} {total:7d} {total // 4:8d} {'':6s} {cut_lines:11d} {cut_chars:11d}")
    for extra in ("tools", "examples"):
        size = sum(f.stat().st_size for f in (skill / extra).rglob("*") if f.is_file() and f.suffix in (".py", ".md"))
        print(f"{extra + '/*.py':28s} {size:7d} {size // 4:8d}")
    for f in ("tools/report.py", "tools/tabular.py", "tools/report_page.html", "manual.html", "reference/capabilities.json"):
        if (skill / f).exists():
            print(f"{f:28s} {(skill / f).stat().st_size:7d} {(skill / f).stat().st_size // 4:8d}")
    multi = {c: fs for c, fs in claims.items() if len(fs) >= 3}
    print(f"\n{len(claims)} claims cited; {sum(len(fs) > 1 for fs in claims.values())} on more than one page, {len(multi)} on three or more:")
    for c, fs in sorted(multi.items(), key=lambda kv: -len(kv[1]))[:14]:
        print(f"   {c:34s} {len(fs)} pages: {', '.join(sorted(f.replace('reference/', '') for f in fs))}")
    dup = {k: fs for k, fs in sentences.items() if len(fs) > 1}
    print(f"\n{len(dup)} sentences (over 60 characters) appear word for word on more than one page; "
          f"{sum(len(k) * (len(fs) - 1) for k, fs in dup.items())} repeated characters:")
    for k, fs in sorted(dup.items(), key=lambda kv: -len(kv[0]) * (len(kv[1]) - 1))[:8]:
        print(f"   {len(fs)}x {k[:110]}...  [{', '.join(sorted(f.replace('reference/', '') for f in fs))}]")
    heads = []
    for p in pages:
        ls = p.read_text().split("\n")
        for i, s in enumerate(ls):
            if s.startswith("## "):
                body = next((x for x in ls[i + 1:] if x.strip()), "")
                if not body or body.startswith("## "):
                    heads.append(f"{p.relative_to(skill)}:{i + 1} {s}")
    print("\nheadings with nothing under them:", heads or "none")


if __name__ == "__main__":
    main()
