"""Download Goldman Sachs Forms 10-Q (2000 Q1 to 2026 Q3) and 10-K (1999 to 2025) from the issuer's
investor-relations site and turn each into layout text with pdftotext.

    python fetch_filings.py            # into $KUMO_CACHE/gsbench/filings (default ~/.cache/kumo-skill)

The file names are the ones the site's own listing pages (/investor-relations/financials/10q and /10k)
linked on 2026-12-02. Nothing downloaded is committed: the filings are the issuer's documents.
"""
from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

BASE = "https://www.goldmansachs.com/investor-relations/financials"
UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) "
      "Version/17.0 Safari/605.1.15")
OUT = Path(os.environ.get("KUMO_CACHE", "~/.cache/kumo-skill")).expanduser() / "gsbench" / "filings"
ORD = {1: "first", 2: "second", 3: "third"}
NTH = {1: "1st", 2: "2nd", 3: "3rd"}
ODD_Q = {(2012, 3): "10q-2012-3q", (2012, 2): "10q-2-q-12", (2012, 1): "10q-2012-1q",
         (2011, 3): "10-q-3-q-2011-pdf", (2011, 2): "10-q-2q-2011", (2011, 1): "10-q-1q-2011",
         (2010, 3): "10q-3q-2010", (2010, 2): "10-q-2-q-2010", (2010, 1): "10-q-2010-1q",
         (2009, 3): "10q-2009-3q", (2009, 2): "10q-2009-2q", (2009, 1): "1-q-2009",
         (2008, 3): "3q-08-10-q", (2008, 2): "10-q-2-quarter-2008", (2008, 1): "feb-2008-10q",
         (2007, 3): "10q-2007-3q", (2007, 2): "10q-2007-2q", (2007, 1): "10q-2007-1q"}
ODD_K = {2012: "2012-10-K", 2009: "2009-10-k-doc", 2008: "2008-10k-doc", 2007: "2007-form-10-k-file", 2006: "2006-10k"}


def documents():
    """(key, url) for every filing: key is 10q-YYYY-qN or 10k-YYYY."""
    out = []
    for y in range(2000, 2027):
        for q in (1, 2, 3):
            if y >= 2021:
                rel = f"10q/{y}/{ORD[q]}-quarter-{y}-10-q"
            elif y >= 2013:
                rel = f"10q/docs/{ORD[q]}-quarter-{y}-10-q"
            elif (y, q) in ODD_Q:
                rel = f"10q/docs/{ODD_Q[(y, q)]}"
            else:
                rel = f"10q/docs/{NTH[q]}-quarter-{y}-pdf"
            out.append((f"10q-{y}-q{q}", f"{BASE}/{rel}.pdf"))
    for y in range(1999, 2026):
        rel = f"10k/{y}/{y}-10-k" if y >= 2021 else f"10k/docs/{ODD_K.get(y, f'{y}-10-k')}"
        out.append((f"10k-{y}", f"{BASE}/{rel}.pdf"))
    return out


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    failed = []
    for key, url in documents():
        pdf, txt = OUT / f"{key}.pdf", OUT / f"{key}.txt"
        if not (pdf.exists() and pdf.stat().st_size > 50_000):
            p = subprocess.run(["curl", "-sS", "-m", "180", "-L", "-A", UA, "-o", str(pdf), "-w",
                                "%{http_code} %{content_type}", url], capture_output=True, text=True)
            if "pdf" not in p.stdout:
                failed.append((key, url, p.stdout.strip()))
                pdf.unlink(missing_ok=True)
                print("FAIL", key, p.stdout.strip(), url, flush=True)
                continue
            time.sleep(0.3)
        if not txt.exists():
            subprocess.run(["pdftotext", "-layout", str(pdf), str(txt)], check=False)
        print("ok  ", key, pdf.stat().st_size, txt.stat().st_size if txt.exists() else "no text", flush=True)
    print(f"{len(documents()) - len(failed)} of {len(documents())} filings in {OUT}; failed: {[f[0] for f in failed]}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
