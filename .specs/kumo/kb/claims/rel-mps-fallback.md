---
id: rel-mps-fallback
status: verified
level: run
tested_by:
- K1-15
origin: Phase 1 (K1-15 r4 on MPS)
---
On Apple MPS, the KumoRelational forward raises NotImplementedError (aten::_convert_indices_from_coo_to_csr is not implemented for MPS); with PYTORCH_ENABLE_MPS_FALLBACK=1 set before Python starts, the same forward runs
