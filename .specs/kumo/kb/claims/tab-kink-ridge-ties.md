---
id: tab-kink-ridge-ties
status: untested
level: run
tested_by:
- K1-19
origin: Phase 1, post hoc from the K1-01 full pass (seeds 0-9 mean RMSE Kumo 0.02811,
  ridge with kink 0.02802); confirmed only on fresh seeds 10-19 in K1-19
scope: 'K1-19: fails its rule, but q = 0.723 after Benjamini-Hochberg over 135 checks
  (two-sided p = 0.696, TOST, n = 10): inconclusive'
---
On the macro panel, a ridge given the true nonlinearity (the kink term) scores within 0.001 RMSE of pooled Kumo Tabular
