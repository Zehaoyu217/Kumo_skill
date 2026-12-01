"""Kumo Engine setup check, from the macOS Setup page of the docs
(https://docs.nvidia.com/sdgm/kumo-engine/get-started-with-kumo-engine/installation/macos.md).
Imports, one small op on the best device, a write to scratch, configure().
Run with the Kumo interpreter and KUMO_SCRATCH set: bin/kumo-env-check does both."""
import os
from pathlib import Path
from tempfile import TemporaryFile

import kumo.engine
import torch
import torch_geometric

device = ("cuda" if torch.cuda.is_available()
          else "mps" if torch.backends.mps.is_available() else "cpu")
values = torch.tensor([1.0, 2.0], device=device)
groups = torch.tensor([0, 0], device=device)
total = torch.zeros(1, device=device).scatter_add_(0, groups, values)
assert total.item() == 3.0

scratch = Path(os.environ["KUMO_SCRATCH"]).expanduser().resolve()
scratch.mkdir(parents=True, exist_ok=True)
with TemporaryFile(dir=scratch) as probe:
    probe.write(b"kumo storage check")
    probe.flush()

kumo.engine.configure(scratch_dir=scratch)
print("Kumo:", kumo.engine.__version__)
print("PyTorch:", torch.__version__, "MPS available:", torch.backends.mps.is_available())
print("PyG:", torch_geometric.__version__)
print("Device:", device)
print("Kumo working directory:", scratch)
