"""One small Kumo Relational forward on Apple MPS through K1-15's own code path; prints one JSON line.

K1-15 runs it in a fresh process twice, without and with PYTORCH_ENABLE_MPS_FALLBACK=1 (the variable is
read when torch starts, so it cannot be toggled inside one process). Records nothing itself.

KUMO_DEVICE=mps python rel_mps_probe.py <seed>
"""
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
os.environ.setdefault("KUMO_DEVICE", "mps")

import baselines as B  # noqa: E402
import generators as GEN  # noqa: E402
from experiments import k1 as K  # noqa: E402

seed = int(sys.argv[1]) if len(sys.argv) > 1 else 0
tabs = GEN.make_vendor_tables(n_vendors=200, months=48, seed=seed)
tr, te = B.vendor_frame(tabs, K.TRAIN_ANCHORS[-1:]), B.vendor_frame(tabs, [K.TEST_ANCHOR])
sc, sq = K.relational_sample(tabs, tr, te, num_neighbors=(8,))
try:
    p = K.relational_forward(sc, sq, seed)
    out = {"ok": True, "n_query": int(len(p)), "fallback": os.environ.get("PYTORCH_ENABLE_MPS_FALLBACK")}
except NotImplementedError as error:
    out = {"ok": False, "error": str(error)[:300], "fallback": os.environ.get("PYTORCH_ENABLE_MPS_FALLBACK")}
print(json.dumps(out))
