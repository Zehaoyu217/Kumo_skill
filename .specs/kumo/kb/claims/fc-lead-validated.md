---
id: fc-lead-validated
status: untested
level: run
tested_by:
- K1-29
origin: added 2026-11-30 after K1-22 r2 refuted the calendar-profile gate; written
  before it ran
scope: 'K1-29: passes its rule, but q = 0.301 after Benjamini-Hochberg over 135 checks
  (two-sided p = 0.248, TOST, n = 10): inconclusive'
---
chronos2_lead uses a covariate only when it also beats y alone on the last 3 origins of the history; a covariate that shares only the series' quarter-end spike then keeps MASE within 0.02 of Chronos-2 alone
