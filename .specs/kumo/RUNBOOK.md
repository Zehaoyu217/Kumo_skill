# Kumo skill runbook

Everything runs from `.specs/kumo/harness/` with the environment in `~/.venvs/kumo-sdm`
(CPython 3.13, the pins in `requirements-tested.txt`, plus statsmodels).

## One command

```bash
cd .specs/kumo/harness && PY=~/.venvs/kumo-sdm/bin/python
$PY env_record.py && $PY run.py --all --pass first && $PY run.py --phase 1 --pass full \
  && $PY promote.py && $PY build.py && $PY lint.py && $PY -m unittest discover -s tests
```

| Step | Writes | Notes |
| --- | --- | --- |
| `env_record.py` | `kb/results/env.jsonl` (append) | versions, cores, RAM, CUDA/MPS, weights load, NIM URL |
| `run.py` | `kb/results/<experiment>.jsonl` (append) | skips cells already recorded under the same spec hash and versions |
| `promote.py` | `kb/results/verdicts.jsonl` (append), claim `status` | the only writer of a claim's status |
| `build.py` | `skills/kumo/SKILL.md`, `skills/kumo/reference/*.md` | from `src/`; keeps a line only when its claims have the status it needs |
| `manual.py` (run by `build.py`) | `skills/kumo/manual.html`, `examples/output/*.txt`, `examples/README.md` | the built skill, tool signatures (ast), claims and the K0-09 record; refuses a K0-09 record made for other example scripts |
| `lint.py` | nothing | exit 1 on an uncited or stale line, R9, root markdown, stale capability cards, a stale manual |
| `../../../skills/kumo/tools/capabilities.py` | `reference/capabilities.json`, `reference/limits.md` | regenerate after any package upgrade |

After editing anything in `skills/kumo/examples/`, bump K0-09's `revision`, then `run.py --experiment K0-09 --pass full`, `promote.py` and `build.py`: the manual quotes only output recorded for the current scripts. Run K0-07 after K0-09: its manual test needs a current K0-09 record.

First install: `uv venv --python 3.13 ~/.venvs/kumo-sdm && uv pip install --python ~/.venvs/kumo-sdm/bin/python -r requirements-tested.txt statsmodels`.

K1-15 (Kumo Relational in process) also needs pyg-lib, which `sdm` does not declare. PyG publishes
no wheel for torch 2.15, so build it against the installed torch (cmake and ninja on `PATH`):

```bash
git clone --depth 1 --branch 0.9.0 --recurse-submodules https://github.com/pyg-team/pyg-lib.git
cd pyg-lib && MACOSX_DEPLOYMENT_TARGET=11.0 FORCE_ONLY_CPU=1 \
  ~/.venvs/kumo-sdm/bin/pip wheel . --no-build-isolation --no-deps -w dist
~/.venvs/kumo-sdm/bin/pip install --no-deps dist/pyg_lib-0.9.0-*.whl
```

## Passes

- `--pass first`: seeds 0 to 2, `size="small"` for every arm whose size is not the factor under test.
- `--pass full`: every seed and the sizes in the spec. `promote.py` prefers full-pass records.
- Phase 0 always runs as one pass. K1-00 stops the run if Nvidia's quickstart numbers are missed.
- Threads: `KUMO_THREADS` (default 4 in Phase 1, 1 for `bench.py` and K0-04). Every record carries it.

## Add an experiment

1. Write `kb/experiments/<ID>.yaml` before running it: `needs`, `question`, `generator`, `factors`,
   `arms`, and `checks`, each with a claim, a rule and both outcomes. Rule types are listed at the top
   of `seed_kb.py` (`beats`, `within`, `greater`, `threshold`, `all_true`, `record`).
2. Add a new claim as `kb/claims/<id>.md` with `status: seed` (never set any other status by hand).
3. Implement `def k1_xx(spec, cell, opts)` in `experiments/k1.py` (or a new module: `k5.py` for round 5,
   `k6.py` for round 6) returning
   `{"data_sha", "arms": {name: {"arm", "metrics", "warnings", "error"}}, "baseline"}`, and register it.
   Use `experiments/common.py` for every model call: one-frame encoding, seeded generators, labels.
4. `run.py --experiment <ID> --pass first`, then `promote.py`.

Editing a spec changes its hash, so its next run records afresh; old records stay as history.

## Rules this harness keeps

- Results are append-only. A rerun appends; nothing is edited or deleted.
- Every generator call is seeded and the context frame's hash goes in the record (`data_sha`).
- No Kumo score without the baseline on the same rows in the same record (`baseline`).
- Nothing is tuned on query rows. K1-12's recalibration fits on the held-out last training anchor.
- A check whose arm raised is untested, never a pass or a fail: fix the run and rerun under a new
  spec revision. A metric missing or undefined in a cell drops that cell; with values in fewer
  than half the cells the check is untested (`tests/test_promote.py`).
- A `beats` check needs the mean paired difference beyond 2 standard errors; a split (a better in
  20 to 80 percent of cells) is mixed, anything else untested and inconclusive.
- Multiplicity: every Phase-1 check with sampling error also gets a one-sided p-value for its pass and
  its fail side (paired t for `beats` and `greater`, two one-sided tests for `within`, a one-sample t, an
  exact binomial on true/false cells or a sign test for every-cell rules on `threshold`). Benjamini-Hochberg
  at q = 0.05 runs over that family; a pass or a fail with q above 0.05 is untested (inconclusive), with
  the reason in the verdict. Holm is recorded beside it. `promote.py --dry --no-gate` shows the rules alone.
  Write a 10-seed claim about a share of yes/no cells with its threshold in mind: 10 of 10 cannot show a
  rate of 0.8 or more (0.8^10 = 0.11); use more seeds or a per-cell rate.
- Source lines may cite `[claim: x=untested]` to state a measurement that did not settle its claim.
- `KUMO_RELATIONAL_EXPLAIN_LLM_API_KEY` is never set; explanations pass `skip_summary=True`.
- `check_skills.py` is not in this repository; `lint.py` checks R9 (15,000 body characters), the
  root-markdown rule and the front matter by hand. Run the real script when it is available.
