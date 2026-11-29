---
id: ops-pyg-lib
status: verified
level: run
tested_by:
- K1-15
origin: Phase 1 (K1-15 r3 full pass)
---
structured-data-models does not declare pyg-lib, yet sdm.relational.RelationalSampler raises ImportError without it; install pyg-lib matching the torch build (no prebuilt wheel for torch 2.15 on macOS arm64: build pyg-lib 0.9.0 from source)
