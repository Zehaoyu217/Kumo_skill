---
id: fc-lead-calendar-gated
status: untested
level: run
tested_by:
- K1-22
origin: added 2026-11-30 after grill round 5 (GRILL-r5.md), before K1-22 ran
scope: 'K1-22: fails its rule, but q = 0.444 after Benjamini-Hochberg over 135 checks
  (two-sided p = 0.398, TOST, n = 10): inconclusive'
---
With the calendar profile removed before correlating, chronos2_lead leaves out a covariate that only shares the series' quarter-end spike: its MASE stays within 0.02 of Chronos-2 alone
