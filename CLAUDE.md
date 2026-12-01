# Kumo_skill: Kumo Engine experiments workspace

This folder is where Kumo Engine experiments are planned, run, recorded and compared. Kumo Engine
is NVIDIA's open engine (github.com/NVIDIA/kumo-engine, Apache-2.0) for training graph models on
relational data: tables → graph → predictive query (PQL) → snapshot → training table → model plan → `Trainer.fit`.

## Start of every session

1. `bin/kumo-env-check`: can this machine run Kumo now (interpreter, engine, device, scratch,
   skill build, docs snapshot)? Every failure prints its fix.
2. `bin/kumo-exp list`: the experiments and their latest runs. Resume rather than duplicate.
3. For any experiment work, load the `kumo-experiments` skill. It routes Kumo code to the
   official `kumo-data-science` skill (`.claude/skills/kumo-data-science`), whose intake gates
   (confirm graph, confirm task, write one notebook, run only when asked) always apply.

## Where things are

| What | Where |
|---|---|
| Experiments (committed) | `experiments/E###-slug/` with PLAN.md, RESULT.md, run scripts, `runs/<run_id>/run.json` + `evidence/` |
| Registry | `experiments/INDEX.md` (`bin/kumo-exp index`) |
| Run recorder | `lib/kumo_exp.py` (`Run`), stdlib only |
| CLI | `bin/kumo-exp new/list/show/compare/index` |
| Docs snapshot (111 pages of docs.nvidia.com, 2026-11-28; not committed) | `$KUMO_DOCS`, downloaded by `bin/kumo-docs --refresh`; page map `bin/kumo-docs --map`; search `bin/kumo-docs <regex>` |
| Official agent skill (vendored, unmodified) | `.claude/skills/kumo-data-science/` (SKILL-BUILD line in its SKILL.md) |
| Paths shared by every session and worktree | `kumo.env`: `KUMO_VENV` ~/.venvs/kumo, `KUMO_SRC`/`KUMO_CACHE` ~/.cache/kumo-skill, `KUMO_SCRATCH` ~/.cache/kumo-skill/scratch, `KUMO_DOCS` ~/.cache/kumo-skill/docs/kumo-engine, `KUMO_DATA` data/ and `KUMO_ARTIFACTS` artifacts/ of the main checkout |

`data/`, `artifacts/`, scratch, the docs snapshot and the venv are never committed. Retrieve from docs and source
with grep (`bin/kumo-docs`) and read only the lines you need. Don't open whole pages, and don't
answer Kumo API questions from memory.

## Engine status on this Mac (checked 2026-11-28)

- PyPI `kumo-engine` 1.0.0 and 1.0.1 ship only a Linux x86_64 wheel, so `pip install` fails on
  macOS arm64. The repo's `main` already builds macOS arm64 wheels (faiss-cpu, native DiskGraph),
  so the next release should install directly. Then run `bin/kumo-setup`.
- Until then, `bin/kumo-build-from-source` clones `main`, builds the wheel with cargo
  (Rust is installed), installs it into `~/.venvs/kumo` with jupyter, and installs the skill
  built from the same commit. It needs the user's go-ahead: it downloads and compiles third-party code.
- Or write notebooks here and run them on a Linux NVIDIA GPU machine, Databricks or Snowflake.
  The skill's host adapters cover those (`.claude/skills/kumo-data-science/hosts/`).
- Apple GPU runs use `mps` (or `cpu`); fine for small data, not representative of GPU timings.

## Conventions

- One change per variant; protocol fixed in PLAN.md before the first run; select on validation,
  read test once. The details are in the kumo-experiments skill.
- Commit experiment folders (PLAN, scripts, run.json, evidence, RESULT) as they progress. Never
  commit data, model bundles, predictions or credentials.
- Run Kumo code with `$KUMO_VENV/bin/python` after `source kumo.env`.
- The GitHub repository is public (Apache-2.0: `LICENSE`, `NOTICE`). Committed files carry no personal
  names, home-folder paths or credentials; the run recorder and the benchmark write the home folder as `~`.
