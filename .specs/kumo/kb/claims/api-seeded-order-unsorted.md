---
id: api-seeded-order-unsorted
status: verified
level: run
tested_by:
- K0-04
origin: Phase 0
---
A seeded generator fixes the class column order but does not sort it (['1','0'] here), so a seed alone does not make positional reads safe
