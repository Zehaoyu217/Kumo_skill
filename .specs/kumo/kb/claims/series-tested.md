---
id: series-tested
status: verified
level: run
tested_by:
- K0-07
origin: 'added 2026-12-02 (round 8: a review of the skill on a real series)'
---
tools/series.py scores every model and every simple forecast on the same rolling origins from values known at each origin, its verdict follows the stated rule, and the wrappers refuse missing driver values, covariate columns in another order, a future path without its history and a horizon that disagrees with the future rows