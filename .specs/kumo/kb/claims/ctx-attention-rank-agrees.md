---
id: ctx-attention-rank-agrees
status: mixed
level: run
tested_by:
- K1-42
origin: added 2026-12-01 (round 7), before K1-42 ran; narrowed before its full pass
  to the 10 most-attended rows (over 20 rows the attended/random split alone clears
  0.3)
scope: 'K1-42: mixed'
---
Among a query row's 10 most-attended context rows, attention and the absolute leave-one-out change in the median have a Spearman correlation of at least 0.3 on average