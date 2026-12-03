"""Split the filing snippets into reading batches: pass A in date order, pass B interleaved, so every
filing is transcribed twice by readers that saw different neighbours.

    python make_batches.py <out dir>   # writes batch_A01.txt ... batch_B10.txt, one snippet path per line
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(os.environ.get("KUMO_CACHE", "~/.cache/kumo-skill")).expanduser() / "gsbench"
N = 10


def order(p: Path):
    kind, year, *q = p.stem.split("-")
    return int(year), int(q[0][1]) if q else 4, kind


def main():
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    files = sorted((ROOT / "snippets").glob("*.txt"), key=order)
    size = -(-len(files) // N)
    batches = {f"A{i + 1:02d}": files[i * size:(i + 1) * size] for i in range(N)}
    batches.update({f"B{i + 1:02d}": files[i::N] for i in range(N)})
    for name, fs in batches.items():
        (out / f"batch_{name}.txt").write_text("\n".join(str(f) for f in fs) + "\n")
        print(name, len(fs), sum(f.stat().st_size for f in fs), fs[0].stem, "..", fs[-1].stem)


if __name__ == "__main__":
    main()
