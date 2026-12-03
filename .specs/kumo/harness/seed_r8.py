"""Seed round 8's claims (status: seed): a real series, the ship rule, the report's folds, tools/series.py.

python seed_r8.py            # creates missing claim files only; never overwrites

Each claim was written before its experiment ran (K1-46, K1-47, K1-48) or registers a result first seen in
an informal run (K1-45 and K1-50: stated in their specs); K1-51 was written before it ran, after a table of the sessions; K1-52 registers a result seen for one of its three
models (stated in its spec). promote.py is the only writer of any other status.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kb import CLAIMS, dump_front  # noqa: E402

GS = "On Goldman Sachs' quarterly FICC + Equities net revenues (111 fiscal quarters, 15 market drivers with their actual paths for the next 12 quarters, 16 origins)"
GS52 = ("On Goldman Sachs' quarterly FICC + Equities net revenues (tools/series.py's backtest with an origin at every quarter, 12 quarters "
        "each, its three Kumo models against each of its five simple forecasts, five market drivers)")
ORIGIN = "added 2026-12-02 (round 8: a review of the skill on a real series)"
CLAIMS_R8 = [
    ("gs-tab-change-beats-level", f"{GS}, Kumo Tabular with the change since the origin as target beats Kumo Tabular on the level with the scenario drivers on the query rows, on MASE over 12 quarters", ["K1-45"]),
    ("gs-tab-change-beats-snaive", f"{GS}, Kumo Tabular with the change since the origin as target beats a seasonal-naive forecast on MASE", ["K1-45"]),
    ("gs-chronos-cov-beats-none", f"{GS}, Chronos-2 given the drivers' future paths beats Chronos-2 on the series alone on MASE", ["K1-45"]),
    ("gs-chronos-cov-beats-mean", f"{GS}, Chronos-2 given the drivers' future paths beats the mean of the last 8 quarters on MASE", ["K1-45"]),
    ("gs-level-beats-mean", f"{GS}, Kumo Tabular on the level with the scenario drivers on the query rows beats the mean of the last 8 quarters on MASE", ["K1-45"]),
    ("ship-gate-floor", "Shipping the best simple forecast unless a Kumo model beats it on the backtest by more than 2 paired standard errors costs at most 0.05 MASE on the next 12 quarters against always shipping that simple forecast (a real series, 22 origins)", ["K1-46"]),
    ("ship-blend-floor", "Shipping the average of the best simple forecast and the best Kumo model when neither wins costs at most 0.05 MASE against always shipping the simple forecast", ["K1-46"]),
    ("ship-blend-beats-gate", "That average beats shipping by the 2-standard-error gate alone on the next 12 quarters", ["K1-46"]),
    ("ship-lowest-mean-loses", "Shipping whichever forecast has the lowest mean backtest MASE scores worse on the next 12 quarters than the 2-standard-error gate", ["K1-46"]),
    ("ship-recipe-ungated-loses", "Shipping Kumo Tabular on the change target with no backtest scores worse on the next 12 quarters than the 2-standard-error gate", ["K1-46"]),
    ("ship-gate-lets-win", "Where Kumo Tabular beats every simple forecast by a wide margin (K1-43's series), the 2-standard-error gate ships the model in at least 80 percent of seeds", ["K1-47"]),
    ("ship-gate-cost-small", "and its shipped forecast scores within 0.05 MASE of always shipping the model", ["K1-47"]),
    ("rep-random-folds-optimistic", "On a table whose rows are in time order (one series, a slow column and persistent noise), the report's default shuffled folds read at least 20 percent below the error on the next 12 quarters", ["K1-48"]),
    ("rep-time-folds-not-optimistic", "With time= the report's time-ordered folds read no less than 0.8 times the error on the next 12 quarters", ["K1-48"]),
    ("rep-random-folds-false-driver", "With shuffled folds the report ranks a slow column that has no effect on the target as the strongest driver in at least half of the seeds", ["K1-48"]),
    ("rep-time-folds-true-driver", "With time-ordered folds the report ranks the real driver first in at least 70 percent of the seeds", ["K1-48"]),
    ("rep-real-random-folds-optimistic", f"{GS}, the report's shuffled folds read at least 20 percent below the MAE of the same Kumo Tabular fit on the next 12 quarters", ["K1-49"]),
    ("rep-real-time-folds-not-optimistic", f"{GS}, the report's time-ordered folds read no less than 0.8 times the MAE on the next 12 quarters", ["K1-49"]),
    ("rep-real-random-below-time", f"{GS}, the report's shuffled folds read at least 20 percent below its time-ordered folds", ["K1-49"]),
    ("rep-real-order-guard-fires", f"{GS}, the row_order guard refuses the table at every origin when no time order is given", ["K1-49"]),
    ("rep-real-recent-beats-expanding", f"{GS}, time-ordered folds cut from the later half of the rows read closer to the MAE on the next 12 quarters than folds that start from the oldest quarter of the rows", ["K1-49"]),
    ("rep-real-recent-beats-shuffled", f"{GS}, those recent time-ordered folds read closer to the MAE on the next 12 quarters than shuffled folds", ["K1-49"]),
    ("rep-real-shuffled-claims-win", f"{GS}, the report with shuffled folds claims a win over its best baseline (interval excluding zero) at half of the origins or more", ["K1-49"]),
    ("rep-real-recent-claims-win", f"{GS}, the report with recent time-ordered folds claims such a win at a quarter of the origins or fewer", ["K1-49"]),
    ("rep-real-win-not-real", f"{GS}, Kumo Tabular on the level beats the mean of the last 8 quarters by 10 percent on the next 12 quarters at half of the origins or fewer", ["K1-49"]),
    ("rep-real-shuffled-top-slow", f"{GS}, the report with shuffled folds names a slow column (lag-1 autocorrelation 0.9 or more) as the strongest driver at half of the origins or more", ["K1-49"]),
    ("rep-real-recent-top-slow", f"{GS}, the report with recent time-ordered folds names a slow column as the strongest driver at a quarter of the origins or fewer", ["K1-49"]),
    ("ship-blend-bound-in-sessions", "In the round-8 benchmark sessions, where an agent chose the history and the drivers, the average of a Kumo forecast and a simple forecast was never more than 0.19 MASE above that simple forecast alone on the hidden 12 quarters (0.19 is the worst origin of K1-46)", ["K1-50"]),
    ("ship-blend-short-floor", "On Goldman Sachs' quarterly FICC + Equities net revenues (15 market drivers given for the next 12 quarters, 22 origins), with the history cut to its last 52 quarters (5 backtest origins), shipping the average of the best simple forecast and the best Kumo model when neither wins costs at most 0.05 MASE against shipping that simple forecast", ["K1-51"]),
    ("ship-gate-short-floor", "On Goldman Sachs' quarterly FICC + Equities net revenues (15 market drivers given for the next 12 quarters, 22 origins), from the same 5-origin backtest, shipping by the 2-standard-error gate costs at most 0.05 MASE against shipping the simple forecast", ["K1-51"]),
    ("ship-blend-full-beats-short", "On Goldman Sachs' quarterly FICC + Equities net revenues (15 market drivers given for the next 12 quarters, 22 origins), the average chosen on the full history (8 backtest origins) does better against its own simple forecast than the average chosen on the last 52 quarters (5 origins) does against its own", ["K1-51"]),
    ("ship-blend-dense-floor", "On Goldman Sachs' quarterly FICC + Equities net revenues (15 market drivers given for the next 12 quarters, 22 origins), with backtest origins 2 quarters apart on the full history (up to 16), shipping the average costs at most 0.05 MASE against shipping the simple forecast", ["K1-51"]),
    ("ship-se-season-apart", f"{GS52}, with origins one season apart the plain standard error of the mean paired difference is at least 0.8 of its long-run (Newey-West) value", ["K1-52"]),
    ("ship-se-half-season-short", f"{GS52}, with origins half a season apart the plain standard error is at most 0.85 of its long-run value", ["K1-52"]),
    ("ship-se-quarter-season-short", f"{GS52}, with origins a quarter of a season apart the plain standard error is at most 0.75 of its long-run value", ["K1-52"]),
    ("ship-se-counted-close", f"{GS52}, counting an origin closer than a season to the one before it for the share of a season it adds puts the standard error between 0.85 and 1.25 of its long-run value, at half a season apart and at a quarter of a season apart", ["K1-52"]),
    ("ship-se-counted-covers", f"{GS52}, over runs of origins the size a session uses (14 half a season apart, 16 a quarter of a season apart) the mean paired difference lies within 2 of those counted standard errors of the long-run mean in at least 85 percent of runs", ["K1-52"]),
    ("series-tested", "tools/series.py scores every model and every simple forecast on the same rolling origins from values known at each origin, its verdict follows the stated rule, and the wrappers refuse missing driver values, covariate columns in another order, a future path without its history and a horizon that disagrees with the future rows", ["K0-07"]),
]


def main():
    made = 0
    for cid, text, tested in CLAIMS_R8:
        p = CLAIMS / f"{cid}.md"
        if p.exists():
            continue
        p.write_text(dump_front({"id": cid, "status": "seed", "level": "run", "tested_by": tested, "origin": ORIGIN}, text))
        made += 1
    print(f"{made} claim files created, {len(CLAIMS_R8) - made} already there")


if __name__ == "__main__":
    main()
