# Grill round 5: four cold expert reviewers on commit 1bfb399

Lenses: refine, understand, monitor, evidence. Each reviewer read SKILL.md, the reference pages, the
tools, the claims and the records, and ran its own quick checks (CPU, offline, synthetic data). The
reports are in the session transcript; this file keeps the triage. "Convergent" = found independently
by two or more reviewers. Disposition: **fix** (code or wording), **test** (new experiment decides),
**report** (shown by tools/report.py), **scope** (reword the claim's reach), **later**.

| # | Finding | Lenses | Disposition |
| --- | --- | --- | --- |
| 1 | Chronos-2 bands never checked; `chronos2_lead` plugs the covariate's median path in as known, so its 90% band covers about 0.55-0.65 (steps 5-13: 0.55-0.58) against about 0.85 for Chronos-2 alone | all four | fix (propagate the covariate's quantile paths), test (coverage by step), report (coverage by step) |
| 2 | Query features beyond the context are squashed (Standardize + ClipSigma 4 sd, log): predictions and scenario responses cap at the context edge; the only range guard is on the target | all four | fix (`feature_range` guard on predict and scenario), test, report ("outside the evidence") |
| 3 | `lead()` gate passes calendar artefacts: a quarter-end spike with no lead passes 80/80 at lag 13 and worsens MASE | refine, evidence | fix (seasonal-difference before correlating, flag calendar or boundary lags), test |
| 4 | Seed noise never measured; regression predictions move with the seed; `seed=None` unguarded for regression | monitor, refine, understand | fix (`seeded` for regression), report (seed band), test |
| 5 | One estimator runs only the Identity branch of the numeric `Choice` (member_id % 4): a few extreme values wreck it (RMSE 0.31 to 2.15; 0.66 with 4) | understand, refine | test, fix (wording; report flags extreme values and suggests 4+), report (branches used) |
| 6 | "Use all the history" rests on stationary generators; a planted break reverses it | monitor, refine, evidence | test (break generator), scope, report (context-size curve) |
| 7 | Classification and coverage numbers measured at 8 estimators and with integer codes inferred numerical, not the wrapper defaults | refine, evidence, monitor | scope (state the measured setting), later (rerun at defaults) |
| 8 | Missing and unseen categories both become code -1 (an extra lowest level), not "missing"; tabular.md calls it safe | understand, monitor | fix (wording), report (unseen share) |
| 9 | Weights pinned by a tag (v1.0.1); identity card incomplete (licences, Chronos-2 facts, parameter counts) | monitor, understand | report (repo, revision, resolved commit, file sha256), fix (wording) |
| 10 | `sign_check` passes zero-effect drivers and is keyed on the context, not the driver; effect sizes misreported (errors up to 3x, linear worse than kink) | understand, evidence | fix (key on driver; wording), later (placebo band) |
| 11 | Gradient attribution signs flip with the recipe's FlipSign | understand | fix (wording), later |
| 12 | Kumo Forecast reads only the last 512 rows at alpha=1 and turns NaN into 0 in raw units | understand | fix (NaN guard, wording) |
| 13 | Panel baselines cannot represent the generator (common-slope ridge); y_lag4 inside the 16-quarter block is teacher forcing | evidence, refine | scope, later (per-entity baseline arm) |
| 14 | Relational verdict confounded (4 vs 1 estimators, one hop), GBM on same rows unreported | refine, evidence | scope |
| 15 | Duplicate rows of any kind cut AUROC (probe, n=3) | evidence | later (probe only) |
| 16 | Promotion rules pass small margins; no multiplicity control | evidence | later |
| 17 | Contradictions: size advice (small first / keep large), K1-20 optimism said unmeasured, ranges quoted loosely | refine, evidence | fix (wording) |
| 18 | Two `frame_sha` functions disagree; `rows_sha=None` passes `baseline_present` | monitor | fix |
| 19 | Time-series pick rule in explore.md not what timeseries.py does | refine | later |
| 20 | `cross_channel=True` presented as a step, evidence only shows it changes the output | refine | scope |
| 21 | No monitoring layer; a Fit cannot be saved | monitor | fix (report.py profile + monitor, fitted.save/load) |
| 22 | Empty duplicated "## Upstream documentation, untested" headings on every page | refine | fix (build.py) |
| 23 | `Probabilities.labels` keeps "1.0"; `created` is naive local time; K0-10 cited but missing | refine, monitor | fix |
