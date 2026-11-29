---
id: leak-static-table
status: verified
level: run (GBM)
tested_by:
- K1-11
- K2-08
origin: brief seed table
scope: K2-08 untested (needs nim)
---
A column on a table with no time column leaks the future in a backtest
