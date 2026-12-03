---
id: tune-query-optimism
status: untested
level: run
tested_by:
- K1-20
origin: added 2026-11-29 for the manual's tuning section, before K1-20 ran
scope: 'K1-20: passes its rule, but q = 0.381 after Benjamini-Hochberg over 135 checks
  (two-sided p = 0.327, one-sample t, n = 10): inconclusive'
---
On the macro panel, picking the Kumo Tabular setting on the query rows reports a test RMSE at least 1% lower, on average, than the validation-picked setting achieves on the same rows
