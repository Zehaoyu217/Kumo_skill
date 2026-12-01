---
name: kumo-experiments
description: "Run Kumo Engine experiments in this workspace end to end: frame one (question, fixed protocol, variants, decision rule) in experiments/E###-slug/PLAN.md, have kumo-data-science write the notebook or script, record every run with lib/kumo_exp.py, compare runs with bin/kumo-exp, and write the verdict in RESULT.md. Use whenever a request mentions an experiment, a run, a variant, an ablation, a baseline, a benchmark, comparing models or plans, or 'try X' with Kumo; also to resume, inspect or summarize earlier experiments."
---

# Kumo Engine experiments

This skill is bookkeeping and method. It writes no Kumo API code of its own: every line of
Kumo code comes from `kumo-data-science` (`.claude/skills/kumo-data-science/SKILL.md`) and its
sub-skills. Without it an agent gets the Kumo Engine API wrong, so load it before writing code.

| Need | Go to |
|---|---|
| Graph, task, notebook or script for a new model | `kumo-data-science` (its intake gates stay in force) |
| A variant: encoders, run mode, sampling, optimizer, architecture, trials, refits | `kumo-data-science/kumo-model-tuning` |
| Trials, selection, learning curves, "is it overfitting?" | `kumo-data-science/kumo-training-diagnostics` |
| Keep a model or outputs beyond scratch | `kumo-data-science/kumo-model-persistence` |
| Explanations of a run | `kumo-data-science/kumo-model-explanations` |
| An API detail | `bin/kumo-docs <regex>` (docs + skill), `bin/kumo-docs --src <regex>` (engine source); `bin/kumo-docs --map` lists pages. Grep, then read the lines you need, never whole pages |

## Lifecycle

1. **Orient.** `bin/kumo-env-check` (can this machine run Kumo right now?) and `bin/kumo-exp list`.
   Resume an existing experiment rather than opening a duplicate.
2. **Frame.** `bin/kumo-exp new <slug> --title "..."` creates `experiments/E###-slug/PLAN.md`.
   Fill it with the user: question, primary validation metric and its direction, decision rule,
   data, the graph and the task (confirmed through the kumo-data-science gates), the protocol held
   fixed across runs, one change per variant, budget. Set `status: confirmed` when the user agrees.
   Nothing runs before that.
3. **Build.** kumo-data-science writes one script or notebook in the experiment folder
   (`E###-slug/run_<label>.py` or `.ipynb`). Add the record around the existing code, without
   changing the Kumo calls:

   ```python
   import sys; from pathlib import Path  # this workspace's lib/, found by walking up from the working folder
   sys.path.insert(0, str(next(p / "lib" for p in (Path.cwd(), *Path.cwd().parents) if (p / "lib" / "kumo_exp.py").is_file())))
   from kumo_exp import Run

   with Run("E001", label="baseline", data=DATA_DIR,
            protocol={"query": QUERY, "prediction_time": str(PREDICTION_TIME), "split": "default"}) as run:
       kumo.engine.configure(scratch_dir=run.scratch)      # one scratch dir per run
       ...                                                # graph, query, snapshot, training table
       model_plan = pquery.suggest_model_plan(snapshot, run_mode=RunMode.FAST)
       run.log_params(variant="baseline", run_mode="FAST")
       trainer = kumo.Trainer(model_plan)
       training_result = trainer.fit(training_table, snapshot=snapshot)
       run.record_training(training_result, plan=model_plan)
       # predictions or retained bundles go under run.artifacts, never into git
   ```

   The `protocol` dict is what makes runs comparable. Put in it exactly what PLAN.md says is held
   fixed, and the same values for every variant.
4. **Run.** Only when the user asks (a kumo-data-science rule). Use the Kumo interpreter
   (`$KUMO_VENV/bin/python`, with `source kumo.env` first). Long fits: run in the background and
   tell the user the run id and where `run.json` is. A smoke test is labelled `smoke` and decides nothing.
   Never silently reduce epochs or turn off refits.
5. **Record.** `run.json` is written at start, on each `record_*` call and at exit, including
   `failed` and `interrupted` runs with their traceback. Do not hand-edit metrics; add a note
   with `run.note(...)` or in PLAN.md instead. Failed runs stay: they are evidence.
6. **Compare.** `bin/kumo-exp compare E001 [E002 ...]` shows validation metrics, marks the best
   ok run per metric when the direction is known, and warns when protocol or data fingerprints
   differ. Different fingerprints mean the runs are not comparable. Explain why, do not rank them.
   For trials and curves of a single run, use kumo-training-diagnostics on `paths.kumo_run_dir`
   (or the copied `evidence/` if scratch is gone).
7. **Conclude.** Write `RESULT.md` from `experiments/_template/RESULT.md` against the decision rule
   in PLAN.md. Read test metrics (`compare --all`) once, for the chosen variant. Set `status: done`,
   run `bin/kumo-exp index`, commit the experiment folder.

## Rules that keep experiments honest

- Select on validation and keep test for the final read. `test_refit_*` is a different evaluation
  from `test_*`; a full refit is not a held-out estimate.
- Missing metrics are unavailable, not zero; run.json lists them in `metrics_unavailable`.
- One variable per variant. If two things changed, say so in the verdict, or split the variant.
- Same snapshot source, population, split and prediction time across compared runs. The
  fingerprints in run.json are the check, and are only as good as the `protocol` you pass.
- Record the selected trial and refit (`selection` in run.json, from best_trainer.json).
- Prediction time is a naive datetime, read as UTC. A timezone-aware one raises.
- On this Mac, Kumo trains on `mps` or `cpu`. Wall times are not comparable to NVIDIA GPU
  numbers, so record the device (run.json `env.device`) and do not compare durations across devices.
- Inputs live in `$KUMO_DATA`, outputs in `$KUMO_ARTIFACTS`, working files in `$KUMO_SCRATCH`.
  None of them go into git; credentials never go anywhere in this repo.
