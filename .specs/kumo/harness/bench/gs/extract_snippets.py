"""Cut each filing's text down to the cover lines and the windows around its FICC and Equities table rows.

    python extract_snippets.py         # filings/*.txt -> snippets/<key>.txt, with the filing's line numbers

A reader (a person or a small model) then needs about 3,000 tokens per filing instead of 700,000. The row
patterns only choose which lines to show; no number is parsed here.
"""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path

ROOT = Path(os.environ.get("KUMO_CACHE", "~/.cache/kumo-skill")).expanduser() / "gsbench"
SRC, OUT = ROOT / "filings", ROOT / "snippets"
NUM = r"\(?\$?\s?\d[\d,]{2,}\)?"
# a FICC row: the label anywhere on the line (two-column pages put it mid-line), leaders, then two numbers
ROW = re.compile(r"(FICC|Fixed Income, Currency and Commodities|Client Execution)\b[^\d$(]{0,150}" + NUM
                 + r"\D{1,40}" + NUM)
# to fiscal 2003 equity commissions sat in another segment's table (Asset Management and Securities Services)
COMM = re.compile(r"^\s*Commissions\b(?! and fees)[^\d$(]{0,150}" + NUM + r"\D{1,40}" + NUM)
COVER = re.compile(r"(quarterly period ended|fiscal year ended|for the year ended|fiscal quarter ended)", re.I)
BEFORE, AFTER, CAP = 22, 14, 22_000


# wide tables put the numbers more than 150 characters from a wrapped FICC label: the Equities subtotal
# two to ten lines below it anchors the same table
ANCHOR = re.compile(r"(Total Equities|Equities trading|Equities client execution)\b")


def windows(lines, commissions=False):
    strong = [i for i, s in enumerate(lines)
              if ROW.search(s) or ANCHOR.search(s) or (commissions and COMM.search(s))]
    spans = []
    for i in strong:
        a, b = max(0, i - BEFORE), min(len(lines), i + AFTER + 1)
        if spans and a <= spans[-1][1]:
            spans[-1][1] = max(spans[-1][1], b)
        else:
            spans.append([a, b])
    return spans, len(strong)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    bad = []
    for f in sorted(SRC.glob("*.txt")):
        # split on newlines only (splitlines would also break at pdftotext's page feeds and shift the numbers
        # away from what grep and a reader's file tool show); squeeze the long space runs of wide tables
        lines = [re.sub(r"(?:• ?){6,}.*", " ....", re.sub(r" {6,}", "     ", s.replace("\f", "")))
                 for s in f.read_text(errors="replace").split("\n")]
        cover = [i for i, s in enumerate(lines[:400]) if COVER.search(s)][:3]
        spans, n_strong = windows(lines, commissions=int(f.stem.split("-")[1]) <= 2004)
        parts = [f"FILING {f.stem}  ({len(lines)} lines of text; line numbers are the filing's)"]
        for i in cover:
            parts.append("--- cover ---")
            parts += [f"{j + 1:6d}| {lines[j][:200]}" for j in range(max(0, i - 2), min(len(lines), i + 4))]
        size = sum(len(p) for p in parts)
        blocks = []
        for a, b in spans:
            block = [f"{j + 1:6d}| {re.sub(r'(?:[ÏÌ*]|[.] ?){6,}', ' .... ', lines[j])[:230]}" for j in range(a, b)]
            text = " ".join(lines[a:b]).lower()
            blocks.append((0 if "net revenues" in text else 1, a, b, block))
        chosen = []
        for _, a, b, block in sorted(blocks, key=lambda t: (t[0], t[1])):   # revenue tables first, then page order
            add = sum(len(s) + 1 for s in block)
            if size + add > CAP and len(chosen) >= 2:
                continue
            chosen.append((a, b, block))
            size += add
        shown = len(chosen)
        for a, b, block in sorted(chosen, key=lambda t: t[0]):
            parts.append(f"--- table window, lines {a + 1} to {b} ---")
            parts += block
        (OUT / f"{f.stem}.txt").write_text("\n".join(parts) + "\n")
        if n_strong == 0:
            bad.append(f.stem)
        print(f"{f.stem}: {n_strong} FICC rows, {len(spans)} windows ({shown} shown), {size} chars", flush=True)
    print("no FICC table row found in:", bad)
    return 0


if __name__ == "__main__":
    sys.exit(main())
