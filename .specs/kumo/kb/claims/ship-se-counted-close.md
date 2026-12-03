---
id: ship-se-counted-close
status: verified
level: run
tested_by:
- K1-52
origin: 'added 2026-12-02 (round 8: a review of the skill on a real series)'
scope: 'K1-52 untested (passes its rule, but q = 0.103 after Benjamini-Hochberg over
  135 checks (two-sided p = 0.0735, one-sample t, n = 15): inconclusive)'
---
On Goldman Sachs' quarterly FICC + Equities net revenues (tools/series.py's backtest with an origin at every quarter, 12 quarters each, its three Kumo models against each of its five simple forecasts, five market drivers), counting an origin closer than a season to the one before it for the share of a season it adds puts the standard error between 0.85 and 1.25 of its long-run value, at half a season apart and at a quarter of a season apart