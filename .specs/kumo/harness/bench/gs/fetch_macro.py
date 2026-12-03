"""Download the daily market series the GS benchmark's quarterly drivers are built from.

    python fetch_macro.py              # into $KUMO_CACHE/gsbench/macro (default ~/.cache/kumo-skill)

FRED (fredgraph.csv, no key): VIX, Treasury yields, federal funds, Moody's Baa spread, dollar indexes, WTI,
Nasdaq Composite. Yahoo Finance through yfinance: S&P 500 with share volume, and the ICE BofA MOVE index.
Needs pandas and yfinance. Nothing downloaded is committed (several series carry their own licences).
"""
from __future__ import annotations

import io
import os
import subprocess
import sys
from pathlib import Path

import pandas as pd

OUT = Path(os.environ.get("KUMO_CACHE", "~/.cache/kumo-skill")).expanduser() / "gsbench" / "macro"
FRED = {"VIXCLS": "CBOE Volatility Index (VIX), close", "DGS10": "10-year Treasury constant maturity yield, percent",
        "DGS2": "2-year Treasury constant maturity yield, percent", "DGS3MO": "3-month Treasury yield, percent",
        "DFF": "federal funds effective rate, percent", "BAA10Y": "Moody's Baa corporate yield minus 10-year Treasury",
        "DTWEXBGS": "nominal broad US dollar index (2006 on)", "DTWEXB": "trade-weighted broad dollar index (to 2019)",
        "DCOILWTICO": "WTI crude oil, dollars per barrel", "NASDAQCOM": "Nasdaq Composite index"}
YAHOO = {"^GSPC": ("sp500", "S&P 500 index: close and share volume"), "^MOVE": ("move", "ICE BofA MOVE index, close")}


def fred(sid: str) -> pd.DataFrame:
    url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}&cosd=1997-01-01"
    p = subprocess.run(["curl", "-sS", "-m", "90", "-L", url], capture_output=True, text=True)   # default agent: FRED resets browser-like ones
    df = pd.read_csv(io.StringIO(p.stdout))
    df.columns = ["date", "value"]
    df["value"] = pd.to_numeric(df["value"], errors="coerce")
    return df.dropna()


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    notes = []
    for sid, what in FRED.items():
        df = fred(sid)
        if len(df) < 1000:
            print("FAIL", sid, len(df))
            return 1
        df.to_csv(OUT / f"{sid}.csv", index=False)
        notes.append(f"{sid}\tFRED\t{what}\t{df['date'].iloc[0]}\t{df['date'].iloc[-1]}\t{len(df)}")
    import yfinance as yf
    for ticker, (name, what) in YAHOO.items():
        h = yf.Ticker(ticker).history(start="1997-01-01", auto_adjust=False)
        if len(h) < 1000:
            print("FAIL", ticker, len(h))
            return 1
        df = pd.DataFrame({"date": h.index.strftime("%Y-%m-%d"), "close": h["Close"].to_numpy(), "volume": h["Volume"].to_numpy()})
        df.to_csv(OUT / f"{name}.csv", index=False)
        notes.append(f"{name}\tYahoo Finance {ticker}\t{what}\t{df['date'].iloc[0]}\t{df['date'].iloc[-1]}\t{len(df)}")
    (OUT / "SOURCES.tsv").write_text("series\tsource\twhat\tfirst\tlast\trows\n" + "\n".join(notes) + "\n")
    print("\n".join(notes))
    return 0


if __name__ == "__main__":
    sys.exit(main())
