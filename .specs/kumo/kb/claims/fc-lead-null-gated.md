---
id: fc-lead-null-gated
status: verified
level: run
tested_by:
- K1-22
- K1-29
origin: added 2026-11-29 after round 3 of the cost-and-effect benchmark, before K1-22
  ran
scope: 'K1-22 untested (passes its rule, but q = 0.301 after Benjamini-Hochberg over
  135 checks (two-sided p = 0.25, TOST, n = 10): inconclusive)'
---
Given a covariate unrelated to y, chronos2_lead's gate (|r| above 3 / sqrt(n)) leaves it out, so its MASE stays within 0.02 of Chronos-2 alone
