---
id: fc-mps
status: verified
level: run
tested_by:
- K0-08
origin: Phase 3 (blind agent R found the chronos2 wrapper left its inputs on CPU);
  K0-08 r2
---
On Apple MPS, Kumo Forecast raises TypeError even with float32 inputs on the device (sdm.nn.revin casts to float64 inside the forward), so it runs on CPU only; Chronos-2 runs on MPS and matches its CPU output within 1e-3
