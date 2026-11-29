# Kumo_skill

A Claude Code workspace for Kumo Engine experiments (github.com/NVIDIA/kumo-engine).
Open a session here (`cd ~/Developer/Kumo_skill && claude`) and it starts ready: `CLAUDE.md`
briefs it, and two project skills load on demand:

- `kumo-data-science`: NVIDIA's official agent skill (vendored, unmodified), which writes correct
  Kumo Engine code: graph and task intake, one notebook, run only when asked.
- `kumo-experiments`: this workspace's method on top: PLAN → runs → compare → RESULT, with every
  run recorded as `experiments/E###-slug/runs/<run_id>/run.json`.

| Command | Does |
|---|---|
| `bin/kumo-env-check` | Is the engine importable, on which device, with which scratch and skill build |
| `bin/kumo-exp new <slug>` / `list` / `show E001` / `compare E001 E002` / `index` | Experiments and runs |
| `bin/kumo-docs <regex>` / `--map` / `--src <regex>` / `--refresh` | Grep the docs snapshot, skill and engine source |
| `bin/kumo-setup` | Install kumo-engine from PyPI + the matching skill (Linux x86_64 today; macOS from the next release) |
| `bin/kumo-build-from-source [ref]` | Build and install kumo-engine on this Mac from the repo (`main` already builds macOS arm64) |
| `python3 tests/test_kumo_exp.py` | End-to-end test of the recorder and CLI (no Kumo needed) |

Paths shared by every session are in `kumo.env`. Inputs, outputs, scratch and the venv stay out of git.
