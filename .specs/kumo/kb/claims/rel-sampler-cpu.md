---
id: rel-sampler-cpu
status: verified
level: run
tested_by:
- K1-15
origin: Phase 1 (K1-15 r2 on MPS)
---
sdm.relational.RelationalSampler needs the relational data on CPU (PyGLibRelationalSampler raises ValueError for MPS tensors); sample on CPU and move the sampled tables to the model's device
