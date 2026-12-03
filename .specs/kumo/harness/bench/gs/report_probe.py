"""What does the skill's post-fit report say about a forecast of the Goldman Sachs series?

    ~/.venvs/kumo-sdm/bin/python report_probe.py [origin quarter, default 2019Q4] [out dir]

Fits the two models the skill's route names at one origin (Chronos-2 with the drivers' paths; Kumo Tabular with
the scenario drivers on the query rows), writes each report, and prints the headline, the cards and the next
steps: the text an agent would quote in its diagnosis.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import reference as R  # noqa: E402

sys.path.insert(0, str(R.SKILL / "tools"))


def show(name, P, secs):
    print(f"\n===== {name}  ({secs:.0f}s)")
    head = P.get("headline") or {}
    print("headline:", json.dumps(head, default=str)[:900])
    for tab, cards in (P.get("cards") or {}).items():
        for c in cards:
            print(f"  card [{tab}] {c.get('title')}: {c.get('value')} | {str(c.get('reading'))[:150]}")
    for n in P.get("next") or []:
        print(f"  next [{n.get('level')}] {n.get('text')[:400]}")
    print("gaps:", json.dumps(P.get("gaps"), default=str)[:800])
    print("payload keys:", sorted(P))


def main():
    import forecast as F
    import report as RP
    import tabular as T
    origin = sys.argv[1] if len(sys.argv) > 1 else "2019Q4"
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else HERE / "results" / "report_probe"
    out.mkdir(parents=True, exist_ok=True)
    df = R.load()
    o = list(df["quarter"]).index(origin)
    y = df["revenue"].to_numpy(float)[:o + 1]
    X = df[R.STATIONARY].astype(float)
    t0 = time.time()
    F.chronos2(y, x_hist=X.iloc[:o + 1], x_future=X.iloc[o + 1:o + 1 + R.H], device=R.DEVICE)
    P = RP.collect(None)
    RP.render(P, out / f"chronos2_{origin}.html")
    show("Chronos-2 with 15 driver paths", P, time.time() - t0)
    bt = P.get("backtest") or {}
    print("backtest summary:", json.dumps({k: {"mase": v["mase"], "by_step": [round(x, 2) for x in v["by_step"]]}
                                           for k, v in (bt.get("summary") or {}).items()})[:1200])
    print("paired:", bt.get("paired"), "coverage:", {k: round(v["overall"], 2) for k, v in (bt.get("coverage") or {}).items()})
    cols = ["q"] + R.STATIONARY
    ctx = df.iloc[:o + 1][cols + ["revenue"]].rename(columns={"revenue": "y"}).reset_index(drop=True)
    qry = df.iloc[o + 1:o + 1 + R.H][cols].reset_index(drop=True)
    for label, kw in (("Kumo Tabular, report with default folds", {}),
                      ("Kumo Tabular, report with time= (row order)", {"time": np.arange(len(ctx))})):
        t0 = time.time()
        fit = T.fit(ctx, cols, "y", task="regression", overrides={"q": "categorical"}, device=R.DEVICE, seed=0)
        fit.predict(qry, allow=R.RANGE)
        try:
            P = RP.collect(fit, query=qry, **kw)
            RP.render(P, out / f"tabular_{origin}_{'time' if kw else 'default'}.html")
            show(label, P, time.time() - t0)
            acc = P.get("accuracy") or {}
            print("accuracy:", json.dumps(acc, default=str)[:1500])
        except Exception as error:  # noqa: BLE001
            import traceback
            print(f"\n===== {label}: FAILED {type(error).__name__}: {error}")
            traceback.print_exc(limit=4)


if __name__ == "__main__":
    main()
