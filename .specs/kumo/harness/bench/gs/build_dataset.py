"""Join the quarterly revenue series (assemble.py build) with market drivers aggregated over each fiscal quarter.

    python build_dataset.py            # -> $KUMO_CACHE/gsbench/gs_quarterly.csv and DRIVERS.md beside it

A driver is computed from daily closes inside the quarter's own window (the day after the previous period end
to the period end), so the fiscal quarters that ended in February, May, August and November until 2008 get
the market of their own three months, not of a calendar quarter. Needs pandas.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(os.environ.get("KUMO_CACHE", "~/.cache/kumo-skill")).expanduser() / "gsbench"
MACRO = ROOT / "macro"

DRIVERS = {
    "spx_ret": "S&P 500, percent change from the previous period end to this period end",
    "spx_avg": "S&P 500, average daily close in the quarter",
    "spx_end": "S&P 500, close on the period end",
    "spx_rvol": "S&P 500 realised volatility in the quarter, annualised percent (daily log returns)",
    "spx_volume": "S&P 500 constituents, average daily share volume in the quarter, billions",
    "nasdaq_ret": "Nasdaq Composite, percent change over the quarter",
    "vix_avg": "VIX, average daily close in the quarter",
    "vix_max": "VIX, highest daily close in the quarter",
    "vix_end": "VIX, close on the period end",
    "move_avg": "ICE BofA MOVE index (Treasury implied volatility), average close; missing before November 2002",
    "ust10y_avg": "10-year Treasury yield, average in the quarter, percent",
    "ust10y_chg": "10-year Treasury yield, change from the previous period end, percentage points",
    "ust2y_avg": "2-year Treasury yield, average in the quarter, percent",
    "slope_avg": "10-year minus 2-year Treasury yield, average in the quarter, percentage points",
    "fedfunds_avg": "federal funds effective rate, average in the quarter, percent",
    "baa_spread_avg": "Moody's Baa corporate yield minus 10-year Treasury, average, percentage points",
    "baa_spread_chg": "Baa spread, change from the previous period end, percentage points",
    "usd_ret": "broad trade-weighted US dollar index, percent change over the quarter",
    "usd_avg": "broad trade-weighted US dollar index, average (2006 = the Fed's current index; earlier years spliced)",
    "wti_avg": "WTI crude oil, average in the quarter, dollars per barrel",
    "wti_ret": "WTI crude oil, percent change over the quarter",
    "days": "calendar days in the fiscal quarter",
}


def series(name: str, col: str = "value") -> pd.Series:
    df = pd.read_csv(MACRO / f"{name}.csv", parse_dates=["date"])
    return df.set_index("date")[col].astype(float).sort_index()


def dollar() -> pd.Series:
    """The Fed's current broad index from 2006, the discontinued one before it scaled to meet it on the first shared day."""
    new, old = series("DTWEXBGS"), series("DTWEXB")
    first = new.index[0]
    k = new.loc[first] / old.loc[:first].iloc[-1]
    return pd.concat([old.loc[:first - pd.Timedelta(days=1)] * k, new])


def window(s: pd.Series, a, b) -> pd.Series:
    return s.loc[(s.index > a) & (s.index <= b)]


def at(s: pd.Series, d) -> float:
    """The last value on or before d."""
    v = s.loc[:d]
    return float(v.iloc[-1]) if len(v) else np.nan


def drivers(q: pd.DataFrame) -> pd.DataFrame:
    """q: one row per quarter with period_start (the day before the window opens) and period_end."""
    spx, vol = series("sp500", "close"), series("sp500", "volume")
    ndq, vix, move = series("NASDAQCOM"), series("VIXCLS"), series("move", "close")
    y10, y2, ff, baa = series("DGS10"), series("DGS2"), series("DFF"), series("BAA10Y")
    usd, wti = dollar(), series("DCOILWTICO")
    logret = np.log(spx).diff()
    rows = []
    for a, b in zip(pd.to_datetime(q["prev_end"]), pd.to_datetime(q["period_end"])):
        pct = lambda s: 100.0 * (at(s, b) / at(s, a) - 1.0)                       # noqa: E731
        mv = window(move, a, b)
        rows.append({
            "spx_ret": pct(spx), "spx_avg": window(spx, a, b).mean(), "spx_end": at(spx, b),
            "spx_rvol": 100.0 * window(logret, a, b).std() * np.sqrt(252.0),
            "spx_volume": window(vol, a, b).mean() / 1e9, "nasdaq_ret": pct(ndq),
            "vix_avg": window(vix, a, b).mean(), "vix_max": window(vix, a, b).max(), "vix_end": at(vix, b),
            "move_avg": mv.mean() if len(mv) >= 40 else np.nan,
            "ust10y_avg": window(y10, a, b).mean(), "ust10y_chg": at(y10, b) - at(y10, a),
            "ust2y_avg": window(y2, a, b).mean(), "slope_avg": (window(y10, a, b) - window(y2, a, b)).mean(),
            "fedfunds_avg": window(ff, a, b).mean(), "baa_spread_avg": window(baa, a, b).mean(),
            "baa_spread_chg": at(baa, b) - at(baa, a), "usd_ret": pct(usd), "usd_avg": window(usd, a, b).mean(),
            "wti_avg": window(wti, a, b).mean(), "wti_ret": pct(wti), "days": (b - a).days})
    return pd.DataFrame(rows, index=q.index)


def main():
    q = pd.read_csv(ROOT / "gs_revenue.csv")
    d = drivers(q).round(4)
    out = pd.concat([q, d], axis=1)
    out.to_csv(ROOT / "gs_quarterly.csv", index=False)
    lines = ["# Drivers in gs_quarterly.csv", "",
             "Each is computed from daily closes inside the fiscal quarter's own window (prev_end, period_end].", "",
             "| Column | Meaning |", "| --- | --- |"] + [f"| `{k}` | {v} |" for k, v in DRIVERS.items()]
    lines += ["", "Sources: " + "; ".join(f"{r.series} ({r.source})" for r in
                                         pd.read_csv(MACRO / "SOURCES.tsv", sep="\t").itertuples())]
    (ROOT / "DRIVERS.md").write_text("\n".join(lines) + "\n")
    print(out[["quarter", "period_end", "revenue", "spx_ret", "vix_avg", "move_avg", "ust10y_avg", "baa_spread_avg",
               "usd_ret", "wti_avg", "days"]].to_string(index=False))
    print("missing by column:", {c: int(n) for c, n in out.isna().sum().items() if n})
    return 0


if __name__ == "__main__":
    sys.exit(main())
