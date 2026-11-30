---
id: xai-gradient-exact
status: verified
level: run
tested_by:
- K1-40
origin: added 2026-11-30 (round 6) after the cold review, before K1-40 ran
---
tabular.gradients equals the local derivative of the median (a central difference at 1e-3 SD) within 10 percent, with the same sign, for every column with a non-negligible effect, in every fit
