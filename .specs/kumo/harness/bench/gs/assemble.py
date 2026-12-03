"""Turn the readers' transcriptions into facts, check them, and build the quarterly FICC and Equities series.

    python assemble.py <reads dir> check        # two-pass agreement, arithmetic inside each table, coverage
    python assemble.py <reads dir> vintages     # every reported value of each period, by filing
    python assemble.py <reads dir> build        # -> $KUMO_CACHE/gsbench/gs_revenue.csv (+ printed summary)

A fact is (line item, span, fiscal period) -> value in $ millions, as one filing printed it. Each filing was
transcribed twice by readers that never saw each other's output; a fact is used only when both agree, or
when it was settled by hand in RESOLVED below (each entry cites the filing lines read).
"""
from __future__ import annotations

import json
import os
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(os.environ.get("KUMO_CACHE", "~/.cache/kumo-skill")).expanduser() / "gsbench"

FICC = {"ficc", "total ficc", "ficc client execution", "fixed income, currency and commodities client execution",
        "fixed income, currency and commodities", "fixed income, currency and commodities (ficc)"}
PARTS = {"ficc intermediation", "ficc financing", "equities intermediation", "equities financing",
         "equities trading", "equities commissions", "equities client execution", "commissions and fees",
         "securities services", "commissions", "principal investments", "equities"}

# (filing key, item, period) -> value, read from the filing text where a snippet lacked the table. Each is the
# "Commissions" row of the Asset Management and Securities Services table (filing line in the comment); every
# one is checked in build() against a two-pass fact: the three quarters add to the nine months.
RESOLVED: dict[tuple, int] = {
    ("10q-2000-q1", "commissions", "1999Q1"): 327,     # line 959: 625 | 327
    ("10q-2000-q1", "commissions", "2000Q1"): 625,
    ("10q-2001-q2", "commissions", "2001Q2"): 862,     # line 897: 862 | 556 | 1,640 | 1,181
    ("10q-2001-q2", "commissions", "2001H2"): 1640,
    ("10q-2001-q3", "commissions", "2001Q3"): 649,     # line 917: 649 | 530 | 2,289 | 1,711
    ("10q-2001-q3", "commissions", "2001N3"): 2289,
    ("10q-2002-q2", "commissions", "2002Q2"): 948,     # line 1110: 948 | 862 | 1,693 | 1,640
    ("10q-2002-q2", "commissions", "2002H2"): 1693,
    ("10q-2002-q3", "commissions", "2002Q3"): 838,     # line 1215: 838 | 649 | 2,531 | 2,289
    ("10q-2002-q3", "commissions", "2002N3"): 2531,
}

# The segment definition each fiscal year's numbers are on (see README.md in this folder).
BASIS = [(1999, "A: FICC + Equities + Commissions (1999 segments)"),
         (2003, "B: FICC + Total Equities (commissions inside Equities)"),
         (2006, "C: as B after the fiscal-2006 reclassification"),
         (2010, "D: Institutional Client Services (FICC Client Execution + Equities)"),
         (2019, "E: Global Markets (FICC + Equities, intermediation and financing)"),
         (2022, "F: Global Banking & Markets (FICC + Equities)"),
         (2025, "G: as F after the 2025 reclassification")]
STUB_END = "2008-12-26"          # the one-month period between fiscal 2008 and 2009 (10-Q of March 2009, contents page)
FY1998_END = "1998-11-27"        # 10-K for fiscal 1999, line 121


def norm(label: str) -> str:
    s = re.sub(r"\(\d+\)|\s\d$", "", str(label).lower())
    s = re.sub(r"[^a-z,&() ]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def column(c: str):
    """'3M 2003-02' -> ('3M', 2003, 2); 'FY 2004' -> ('FY', 2004, None)."""
    m = re.fullmatch(r"(1M|3M|6M|9M) (\d{4})-(\d{2})", str(c).strip())
    if m:
        return m.group(1), int(m.group(2)), int(m.group(3))
    m = re.fullmatch(r"FY (\d{4})", str(c).strip())
    return ("FY", int(m.group(1)), None) if m else None


def period(span, year, month):
    """Fiscal label: 2008Q1 for the three months ended February 2008, 2009Q1 for those ended March 2009."""
    if span == "FY":
        return f"{year}FY"
    if span == "1M":
        return f"{year}M{month:02d}"
    q = {2: 1, 3: 1, 5: 2, 6: 2, 8: 3, 9: 3, 11: 4, 12: 4}.get(month)
    return None if q is None else f"{year}{ {'3M': 'Q', '6M': 'H', '9M': 'N'}[span] }{q}"


def facts_of(rec):
    """{(item, period label): value} for one transcription, taking the first table that gives each fact."""
    out, sums = {}, []
    for t in rec.get("tables") or []:
        cols = [column(c) for c in t.get("columns", [])]
        rows = {}
        for r in t.get("rows", []):
            lab = norm(r.get("label", ""))
            if len(r.get("values", [])) == len(cols):
                rows.setdefault(lab, r["values"])
        labels = set(rows)
        ficc = next((l for l in ("ficc", "total ficc", *sorted(FICC)) if l in rows), None)
        eq = "total equities" if "total equities" in rows else ("equities" if "equities" in rows else None)
        take = {"ficc": ficc, "equities": eq}
        if "commissions" in rows and "ficc" not in labels and not (labels & {"total equities", "equities"}):
            take = {"commissions": "commissions"}                     # the Asset Management and Securities Services table
        for item, lab in take.items():
            if lab is None:
                continue
            for c, v in zip(cols, rows[lab]):
                if c is None or v is None:
                    continue
                p = period(*c)
                if p:
                    out.setdefault((item, p), int(v))
        # arithmetic inside the table: the parts must add to the totals the series uses
        for total, parts in (("ficc", ("ficc intermediation", "ficc financing")),
                             ("equities", ("equities intermediation", "equities financing")),
                             ("total equities", ("equities trading", "equities commissions")),
                             ("total equities", ("equities client execution", "commissions and fees", "securities services"))):
            if total in rows and all(p in rows for p in parts):
                for i, c in enumerate(cols):
                    vals = [rows[p][i] for p in parts]
                    if rows[total][i] is not None and None not in vals and abs(sum(vals) - rows[total][i]) > 1:
                        sums.append(f"{total} {t['columns'][i]}: parts {vals} != {rows[total][i]}")
    return out, sums


def load(d: Path):
    """{key: {pass: record}}"""
    by = defaultdict(dict)
    for f in sorted(d.glob("out_*.json")):
        p = f.stem.split("_")[1][0]
        for rec in json.loads(f.read_text()):
            by[rec["key"]][p] = rec
    return by


def order(key):
    kind, year, *q = key.split("-")
    return int(year), int(q[0][1]) if q else 4


def agreed(by):
    """{key: {fact: value}} where both passes agree (or RESOLVED settles it), plus the list of disputes."""
    good, disputes, single = {}, [], []
    for key in sorted(by, key=order):
        fa = {p: facts_of(r)[0] for p, r in by[key].items()}
        if len(fa) < 2:
            single.append(key)
        merged = {(k[1], k[2]): v for k, v in RESOLVED.items() if k[0] == key}
        for fact in sorted(set().union(*fa.values())):
            vals = {p: f.get(fact) for p, f in fa.items()}
            if fact in merged:
                if any(v is not None and v != merged[fact] for v in vals.values()):
                    disputes.append((key, fact, {**vals, "resolved": merged[fact]}))
            elif len(set(vals.values())) == 1 and len(vals) >= 2:
                merged[fact] = next(iter(vals.values()))
            else:
                disputes.append((key, fact, vals))
        good[key] = merged
    return good, disputes, single


def check(d):
    by = load(d)
    good, disputes, single = agreed(by)
    print(f"{len(by)} filings transcribed; {sum(len(v) for v in good.values())} facts agreed by both passes")
    print("filings read by only one pass:", single)
    empty = [k for k in sorted(by, key=order) if not good[k]]
    print("filings with no agreed fact:", empty)
    for key in sorted(by, key=order):
        for p, rec in sorted(by[key].items()):
            for s in facts_of(rec)[1]:
                print(f"ARITHMETIC {key} pass {p}: {s}")
    ends = {k: {p: r.get("period_end") for p, r in v.items()} for k, v in by.items()}
    for k in sorted(ends, key=order):
        if len(set(ends[k].values())) > 1:
            print(f"PERIOD END differs {k}: {ends[k]}")
    print(f"{len(disputes)} disputed or one-sided facts:")
    for key, fact, vals in disputes:
        print(f"   {key:12s} {fact[0]:11s} {fact[1]:8s} {vals}")


def observations(d):
    """{(item, period): [(filing key, value)]} in filing order, from agreed facts only."""
    by = load(d)
    good, _, _ = agreed(by)
    obs = defaultdict(list)
    for key in sorted(good, key=order):
        for (item, p), v in good[key].items():
            obs[(item, p)].append((key, v))
    ends = {}
    for key, recs in by.items():
        e = {r.get("period_end") for r in recs.values()}
        if len(e) == 1:
            ends[key] = e.pop()
    return obs, ends


def vintages(d):
    obs, _ = observations(d)
    for item in ("ficc", "equities", "commissions"):
        print(f"== {item}")
        for (it, p), rows in sorted(obs.items(), key=lambda kv: (kv[0][1][:4], kv[0][1][4:])):
            if it != item:
                continue
            vals = [v for _, v in rows]
            flag = "" if len(set(vals)) == 1 else "   <-- restated"
            print(f"   {p:8s} " + "  ".join(f"{k.replace('10', '')}:{v}" for k, v in rows) + flag)


def last_friday(year: int, month: int) -> str:
    import datetime as dt
    d = dt.date(year + (month == 12), month % 12 + 1, 1) - dt.timedelta(days=1)
    return (d - dt.timedelta(days=(d.weekday() - 4) % 7)).isoformat()


def year_values(obs, item, y, have_next_10k):
    """One fiscal year's four quarters of one line item on a single basis, with where each came from.

    Quarters 1 to 3 are the latest three-month figures printed (the next year's 10-Q restates them when the
    segments changed). The year's total must be on the same basis: when the next year's 10-Qs restated the
    quarters, the 10-K that followed them has it (or this year's own 10-K, which then introduced the change);
    when they did not, this year's own 10-K has it and a later restated total is ignored."""
    def seen(p):
        return obs.get((item, f"{y}{p}"), [])
    q, src, restated = {}, {}, False
    for p in ("Q1", "Q2", "Q3", "N3"):
        rows = seen(p)
        restated |= len({v for _, v in rows}) > 1
    nine = seen("N3")[-1] if seen("N3") else None
    for i in (1, 2, 3):
        rows = seen(f"Q{i}")
        # a quarter whose only figure predates a restatement of its neighbours is rebuilt from the nine months
        stale = restated and rows and all(k.split("-")[1] == str(y) for k, _ in rows) and nine and \
            nine[0].split("-")[1] != str(y)
        if rows and not stale:
            q[i], src[i] = rows[-1][1], rows[-1][0]
    missing = [i for i in (1, 2, 3) if i not in q]
    if len(missing) == 1 and nine:
        i = missing[0]
        q[i] = nine[1] - sum(q[j] for j in (1, 2, 3) if j != i)
        src[i] = f"nine months in {nine[0]} minus the other two quarters"
    annual = seen("FY")
    if annual:
        own = [r for r in annual if r[0] == f"10k-{y}"]
        nxt = [r for r in annual if r[0] == f"10k-{y + 1}"]
        a = (nxt or own)[0] if restated and have_next_10k else (own or annual)[0]
        if nine and all(i in q for i in (1, 2, 3)):
            q[4], src[4] = a[1] - nine[1], f"year in {a[0]} minus nine months in {nine[0]}"
    checks = []
    if nine and all(i in q for i in (1, 2, 3)) and abs(q[1] + q[2] + q[3] - nine[1]) > 2:
        checks.append(f"{item} {y}: Q1+Q2+Q3 = {q[1] + q[2] + q[3]} but nine months = {nine[1]} ({nine[0]})")
    half = seen("H2")
    if half and 1 in q and 2 in q and abs(q[1] + q[2] - half[-1][1]) > 2 and src[1].split("-")[1] == half[-1][0].split("-")[1]:
        checks.append(f"{item} {y}: Q1+Q2 = {q[1] + q[2]} but six months = {half[-1][1]} ({half[-1][0]})")
    return q, src, checks, restated


def build(d):
    import csv
    obs, ends = observations(d)
    years = sorted({int(p[:4]) for (_, p) in obs if p[4] == "Q"})
    rows, problems, prev = [], [], FY1998_END
    for y in years:
        nxt = f"10k-{y + 1}" in ends
        parts = {it: year_values(obs, it, y, nxt) for it in (("ficc", "equities", "commissions") if y <= 2002 else ("ficc", "equities"))}
        for it, (_, _, checks, _) in parts.items():
            problems += checks
        basis = [b for start, b in BASIS if start <= y][-1]
        for i in (1, 2, 3, 4):
            if not all(i in parts[it][0] for it in parts):
                continue
            if i == 4:
                end = ends[f"10k-{y}"]
            else:
                month = {1: 2, 2: 5, 3: 8}[i] if y <= 2008 else {1: 3, 2: 6, 3: 9}[i]
                end = ends.get(f"10q-{y}-q{i}") or (last_friday(y, month) if y <= 2009 else None)
                if end is None:                               # the one 10-Q whose file could not be read
                    end = f"{y}-{month:02d}-30" if month in (6, 9) else f"{y}-{month:02d}-31"
            if y == 2009 and i == 1:
                prev = STUB_END
            ficc = parts["ficc"][0][i]
            eq = parts["equities"][0][i] + (parts["commissions"][0][i] if "commissions" in parts else 0)
            rows.append({"quarter": f"{y}Q{i}", "fiscal_year": y, "fiscal_quarter": i, "prev_end": prev,
                         "period_end": end, "ficc": ficc, "equities": eq, "revenue": ficc + eq, "basis": basis[0],
                         "ficc_source": parts["ficc"][1][i],
                         "equities_source": parts["equities"][1][i] + (f" + commissions: {parts['commissions'][1][i]}" if "commissions" in parts else "")})
            prev = end
    # the cover dates of fiscal 2000 to 2008 must follow the last-Friday rule used for fiscal 1999's quarters
    for key, end in sorted(ends.items()):
        kind, y, *qq = key.split("-")
        if int(y) <= 2008:
            month = {"q1": 2, "q2": 5, "q3": 8}[qq[0]] if qq else 11
            if last_friday(int(y), month) != end:
                problems.append(f"{key}: cover date {end} is not the last Friday of the month ({last_friday(int(y), month)})")
    ROOT.mkdir(parents=True, exist_ok=True)
    with open(ROOT / "gs_revenue.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    for r in rows:
        print(f"{r['quarter']} {r['prev_end']} {r['period_end']} ficc {r['ficc']:6d} eq {r['equities']:6d} total {r['revenue']:6d} {r['basis']}  | {r['ficc_source']} | {r['equities_source']}")
    print(f"{len(rows)} quarters, {rows[0]['quarter']} to {rows[-1]['quarter']} -> {ROOT / 'gs_revenue.csv'}")
    print("PROBLEMS:" if problems else "identities hold: quarters add to the six and nine months printed; cover dates follow the fiscal calendar")
    for p in problems:
        print("  ", p)


if __name__ == "__main__":
    reads = Path(sys.argv[1])
    {"check": check, "vintages": vintages, "build": build}[sys.argv[2]](reads)
