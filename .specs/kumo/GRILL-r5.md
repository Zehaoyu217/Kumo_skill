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

## Outcomes (2026-11-30, commit 3fe5b82 and after)

Every new claim was written, with its pass rule, before its experiment ran; the verdicts are promote.py's.

| # | What was done | Evidence and verdict |
| --- | --- | --- |
| 1 | `chronos2_lead` mixes y over 10 quantile paths of the covariate (default) | K1-22 r2 / K1-29: 90% coverage after the lead 0.58 (plug-in) to 0.80 (0.72 to 0.84 on fresh seeds); fc-lead-bands verified; Chronos-2 alone 0.86 (fc-chronos2-bands verified) |
| 2 | `feature_range` guard on predict (25% of rows) and scenario (any row); report shift panel | K1-23: 97% / 66% / 31% of a true effect at 1 / 2 / 4 SD past the max; the "under half at 2 SD" claim failed, tab-range-cap mixed |
| 3 | Removing the calendar profile was tried and failed; `chronos2_lead` now validates on the last 3 origins | K1-22 r2: fc-lead-calendar-gated refuted (used at every origin, +0.039 MASE); K1-29 fresh seeds: fc-lead-validated verified (+0.013, used at 29%), true lead still wins (0.63 vs 0.69) |
| 4 | `seeded` guard for regression; report seed band | K1-24: single rows move 4 to 14% of RMSE; "more than 10% on every seed" failed, tab-seed-moves-rows refuted (a small effect) |
| 5 | Reference states it; report flags extreme values and suggests 4 estimators | K1-28: RMSE 2.08 (1 estimator) vs 0.72 (4); tab-estimators-outliers verified |
| 6 | Scope wording on "all history"; report context-size curve | reviewer probe quoted as untested |
| 8 | "safe" removed; unseen = missing stated from source; report Effects panel shows it per fit | source read |
| 9 | Report Identity panel: repo, revision (tag flagged), resolved commit, sha256, parameters | K0-10 renders |
| 10, 17 | Slope sizes, size advice, Chronos-2 effect range, MPS per-row differences corrected from the records | K1-04, K1-08, K1-14, K0-06 records |
| 12 | `forecast_nan` guard | K1-25: 4 to 7% of the level (Chronos-2 0.2%); "more than 5% on every seed" failed, fc-nan-zero refuted (7 of 10) |
| 13, 14, 20 | Baseline, relational and cross_channel wording narrowed | K1-01/K1-15/K1-13 records; reviewer recomputations quoted as untested |
| 18 | One frame fingerprint; `baseline_present` needs both fingerprints | unit tests (K0-07 r11) |
| 21 | `tools/report.py` (report + monitor), `fitted.save/load` | K0-10 (api-fit-predict, rep-renders), K1-26 r4 on fresh seeds 30-39 (mon-psi-null: 1.25% false alarms at 100 rows, 1.1% against a 400-row reference; -detects 100%; -naive-noisy 87%; r2 and r3 found the chi-squared threshold and the binomial range test too loose, see its revision note), K1-27 (rep-oof-honest; rep-insample-optimistic refuted: 12% optimistic, not 20%) |
| 22, 23 | One "untested" heading per page; `Probabilities.labels`; UTC times | build, tests |

Left for later: a placebo band for `sign_check` (finding 10), a per-entity linear baseline arm for the panel claims (13), relational settings sweeps (14), the duplicate-row probe (15), multiplicity control in promote.py (16), the time-series pick rule (19), and rerunning the classification claims at the wrapper defaults (7).

## Round 6: the deferred list (2026-11-30)

Every new claim was written, with its pass rule, before its experiment ran; the verdicts are promote.py's, now with
multiplicity control. A cold reviewer then read the round-6 code and found eight bugs, all fixed before the last
runs (listed at the end).

| # | What was done | Evidence and verdict |
| --- | --- | --- |
| 16 | `promote.py`: one-sided p-values for every Phase-1 check with sampling error (paired t, two one-sided tests, one-sample t, exact binomial, sign test), Benjamini-Hochberg at q = 0.05, Holm recorded | 81 checks in the family, 28 also pass Holm; 8 outcomes became untested (inconclusive): Chronos-2's band coverage (0.86 against a bar of 0.85, p 0.57, fc-chronos2-bands), the K1-22 and K1-29 equivalence checks (fc-lead-null-gated in K1-22, fc-lead-validated, p 0.25; fc-lead-calendar-gated, a 0.039 MASE cost, p 0.40), the query-row tuning optimism (4.5 percent carried by one panel, p 0.33, tune-query-optimism), the kinked ridge tie (p 0.70, tab-kink-ridge-ties) and the 50 percent band in K1-06 and K1-30 (tab-quantile-coverage stays verified on its 90 percent checks); the source lines now say 'not settled' where these numbers appear |
| 10 | `sign_check` placebo band (19 placebos, pass at p = 0.05); `placebo_column` shuffles, or with `time=` shifts the driver's series in time | K1-31 (30 seeds): with no band a zero-effect driver passed for one of the two signs in every run (tab-sign-naive-null verified; 33-35 percent with 90 percent of lines, -group verified); the shuffle band let 25 percent of tests through (tab-sign-placebo-null mixed); the true driver passed 30/30 (-power verified). K1-39 (fresh seeds): the time-shift band let 5 percent through, the nominal rate, true driver 30/30 (tab-sign-shift-null, -power verified) |
| 13 | Ridge per line with and without the kink, pooled gradient boosting, scores on the first 4 test quarters; the report's ridge per group | K1-30 (fresh seeds 20-29): Kumo 0.0278, ridge per line 0.0394 (tab-panel-vs-perline verified), ridge per line with the kink 0.0268, ahead 5/10 (tab-panel-perline-kink-wins mixed), gradient boosting 0.0335 (tab-panel-vs-gbm verified), first 4 quarters 0.0271 against 0.0326 (tab-panel-vs-linear-h4 verified) |
| 14 | Fan-out 16, 64, 256; 1 and 4 estimators; flat Kumo Tabular at 1 and 4; gradient boosting on the same rows | K1-32 (5 seeds): at matched estimators flat Kumo Tabular beat Kumo Relational on every seed, 0.773 against 0.730 (1 estimator each) and against 0.746 (4) (rel-inprocess refuted); 4 estimators added 0.015 in 4 of 5 seeds (rel-estimators mixed); no vendor had more than 39 related rows, so 64 and 256 neighbours sampled the same rows and 16 scored 0.736 (rel-neighbors mixed); gradient boosting on the same rows 0.724, level (rel-vs-gbm mixed) |
| 15 | Duplicates of any kind | K1-33: 20 percent random duplicates cut AUROC 0.762 to 0.755 (9/10) and raised the Brier score; the same half twice 0.740 against 0.762 once (tab-duplicates-any, -brier, -vs-unique verified); the report flags exact repeats, the classification example drops duplicate records |
| 7 | Vendor and coverage claims at the wrapper defaults | K1-34 (fresh seeds 10-19): 0.766 against 0.754 for gradient boosting; duplicated positives 0.624 AUROC, mean prediction 0.006; dropped negatives 0.766 and 0.258 (each claim kept its status). K1-30: at 1 estimator the bands held 92.9 and 54.5 percent |
| 6 | A planted break 36 quarters before the context ended; the report's curve now uses the latest time-ordered folds | K1-36: all history still had the lowest mean RMSE (0.0293 against 0.0327 for the last 25), the last 25 won 6/10 (tab-context-break mixed); the stable regime replicated tab-context-more; the curve preferred a recent window in 4/10 runs with the break and 0/10 without (rep-curve-break mixed) |
| 11 | `tabular.gradients`: the explainer's gradients mapped back through the fitted recipe | K1-38 (20 seeds): positive-slope drivers got a positive mean in 97 percent of cases against 52 for the explainer's own signs (xai-true-signs, xai-signs-raw-flip verified); gdp_g within about 10 percent of a 0.05 SD difference (xai-gradient-size verified); over that 0.05 SD step the median moved against the local slope on a moderate column in 6/20 fits (xai-signs-corrected mixed). K1-40: K1-40 (fresh seeds 90-109): the same sign as the local derivative (a 1e-3 SD central difference) on every non-negligible column and within 0.6 percent on average in 20/20 fits (xai-gradient-exact verified); 8 SD past the mean within 10 percent in 15/20, the misses slopes near zero (xai-gradient-far mixed). A count column (5 to 6 values) gave the wrong sign: such columns now get no gradient |
| - | K1-08 inconclusive | K1-37 (30 more seeds): large beat small 22/30 and medium 20/30 (tab-size, tab-size-medium verified) |
| 19 | Time-series pick rule | done in round 5 (K0-09 r8) |

The cold review's eight bugs, all fixed: (1) the report's ridge per group scored NaN overall because early time folds
had no group large enough (it now falls back to the pooled ridge); (2) `gradients()` overstated slopes far past the
range, missing the recipe's log compression (it now measures the recipe's derivative per row; K1-40); (3)
`placebo_column(time=)` on a panel without groups gave every entity the first one's series (it now refuses, and the
report falls back to a shuffle); (4) identical cell values escaped the sign-test fallback by rounding; (5) min/max
threshold rules were all treated as every-cell rules; (6) K1-38's 0.05 SD difference measured smoothness, not the
mapping (K1-40 added); (7) inconclusive beats checks were left out of the Benjamini-Hochberg family; (8) NaN metric
values passed as data. Items 4, 5, 7 and 8 have unit tests in test_promote.py; 1 and 3 in test_report.py and
test_wrappers.py. A further trap found while testing: `report.collect(time="col")` silently failed when the column
was not one of the fit's features; it now raises and says to pass the values.

Blind test (Phase 3) on the round-6 build (seed 43, commit 151f843): 7/7 on both prompts. Revenue: `sign_check` with
time-shift placebo bands before the scenarios; base-year growth RMSE 0.042 against the hidden truth, adverse below base on
12 of 12 lines at 1.04 times the generator's gap. Vendors: AUROC 0.781 on the hidden labels; on its own backtest Kumo
Tabular tied logistic regression (+0.000, SE 0.002). The vendor agent found two report bugs, fixed after the test with a
test each: a numeric column empty in a fold's training rows broke that fold's baselines (gradient boosting raised), and
the segments panel raised on the missing-value bin of a numeric column. REPORT.md was again refused to the subagents;
they handed the report back.

Still open: Phase 2 (a NIM server); a second hop on a schema where it reaches new rows; relational fan-out on a schema
with more than 64 related rows per entity; time-ordered folds give the first fold a small context, and in the revenue
blind run that one fold carried the report's whole "ridge beats Kumo" verdict (folds 2 to 5 were level or Kumo ahead);
`monitor()` counts a macro value shared by every entity in a quarter as many independent rows, so a 48-row scenario
batch with 4 distinct quarters alerted on every driver.
