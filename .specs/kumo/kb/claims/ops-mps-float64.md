---
id: ops-mps-float64
status: verified
level: run
tested_by:
- K0-08
origin: Phase 1 (K1-00 full pass on MPS)
---
On Apple MPS, TableTensor.from_pandas(device="mps") raises TypeError when a column inferred as categorical holds float64 values, and so does building on CPU and calling .to("mps"); casting float64 columns to float32 before from_pandas works
