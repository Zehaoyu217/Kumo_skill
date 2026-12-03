"""Shared plumbing for the kumo knowledge base: paths, claims, specs, records, capabilities.

Claims:   kb/claims/<id>.md    front matter (id, status, level, tested_by) + one-line statement
Specs:    kb/experiments/<id>.yaml
Records:  kb/results/<experiment>.jsonl   append-only, one JSON object per cell x arm
"""
from __future__ import annotations

import datetime as dt
import hashlib
import importlib.metadata as md
import json
import os
import re
import secrets
import sys
from pathlib import Path

import yaml  # transitive dependency of huggingface_hub, which sdm requires

HARNESS = Path(__file__).resolve().parent
SPECS = HARNESS.parent                      # .specs/kumo
KB = SPECS / "kb"
CLAIMS = KB / "claims"
EXPERIMENTS = KB / "experiments"
RESULTS = KB / "results"
REPO = SPECS.parent.parent
SKILL = REPO / "skills" / "kumo"
STATUSES = ("seed", "verified", "refuted", "mixed", "untested")


# ---------------------------------------------------------------- claims
def parse_front(text: str) -> tuple[dict, str]:
    m = re.match(r"---\n(.*?)\n---\n?(.*)", text, re.S)
    if not m:
        return {}, text
    return yaml.safe_load(m.group(1)) or {}, m.group(2)


def dump_front(meta: dict, body: str) -> str:
    return "---\n" + yaml.safe_dump(meta, sort_keys=False, allow_unicode=True).strip() + "\n---\n" + body


def load_claims() -> dict[str, dict]:
    out = {}
    for p in sorted(CLAIMS.glob("*.md")):
        meta, body = parse_front(p.read_text())
        meta["_path"], meta["_body"] = p, body
        out[meta["id"]] = meta
    return out


def write_claim_status(claim_id: str, status: str, scope: str | None = None):
    """Only promote.py calls this."""
    p = CLAIMS / f"{claim_id}.md"
    meta, body = parse_front(p.read_text())
    meta["status"] = status
    if scope:
        meta["scope"] = scope
    elif "scope" in meta and status != "mixed":
        meta.pop("scope")
    p.write_text(dump_front(meta, body))


# ---------------------------------------------------------------- specs
def load_specs() -> dict[str, dict]:
    out = {}
    for p in sorted(EXPERIMENTS.glob("*.yaml")):
        spec = yaml.safe_load(p.read_text())
        spec["_path"] = p
        spec["_sha"] = hashlib.sha256(p.read_bytes()).hexdigest()
        out[spec["id"]] = spec
    return out


# ---------------------------------------------------------------- records
def versions() -> dict:
    def v(name):
        try:
            return md.version(name)
        except md.PackageNotFoundError:
            return None
    return {"sdm": v("structured-data-models"), "client": v("kumo-relational-client"),
            "engine": v("kumo-relational-engine"), "torch": v("torch"), "pyg_lib": v("pyg-lib"),
            "python": ".".join(map(str, sys.version_info[:2]))}


def run_id() -> str:
    return dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + secrets.token_hex(3)


def data_sha(frame) -> str:
    """sha256 of a context frame: pandas -> CSV bytes, ndarray/tensor -> raw bytes."""
    h = hashlib.sha256()
    if hasattr(frame, "to_csv"):
        h.update(frame.to_csv(index=False).encode())
    elif hasattr(frame, "numpy"):
        h.update(frame.detach().cpu().numpy().tobytes())
    else:
        h.update(repr(frame).encode())
    return h.hexdigest()


def append_record(rec: dict):
    RESULTS.mkdir(parents=True, exist_ok=True)
    with (RESULTS / f"{rec['experiment']}.jsonl").open("a") as f:
        f.write(json.dumps(rec, default=_json_default) + "\n")


def _json_default(o):
    if hasattr(o, "item"):
        return o.item()
    if hasattr(o, "tolist"):
        return o.tolist()
    return str(o)


def load_records(experiment: str | None = None) -> list[dict]:
    files = [RESULTS / f"{experiment}.jsonl"] if experiment else sorted(RESULTS.glob("K*.jsonl"))
    out = []
    for f in files:
        if f.exists():
            out += [json.loads(line) for line in f.read_text().splitlines() if line.strip()]
    return out


# ---------------------------------------------------------------- capabilities
def environment() -> dict:
    """Last line of kb/results/env.jsonl (written by env_record.py)."""
    p = RESULTS / "env.jsonl"
    if not p.exists():
        sys.exit("no kb/results/env.jsonl: run `python env_record.py` first")
    return json.loads(p.read_text().splitlines()[-1])


def capabilities() -> dict:
    env = environment()
    gs = Path(os.environ.get("KUMO_CACHE", "~/.cache/kumo-skill")).expanduser() / "gsbench" / "gs_quarterly.csv"
    return {"weights": bool((env.get("weights") or {}).get("loaded")),
            "gpu": bool(env.get("cuda_available")),
            "nim": bool(env.get("nim_url") or os.environ.get("KUMO_RELATIONAL_URL")),
            "gs_data": gs.exists()}             # the real series of K1-45 and K1-46, built by bench/gs (never in git)
