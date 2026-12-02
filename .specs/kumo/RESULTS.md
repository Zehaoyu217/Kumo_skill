# Kumo skill: results

Compiled by `harness/report.py` from `kb/results/*.jsonl`; do not edit by hand.

## Environment

Python 3.13.12 on macOS-26.3.1-arm64-arm-64bit-Mach-O, 15 cores, 48.0 GB RAM, CUDA no, MPS yes. NIM URL: none. Real weights load: yes.

Packages: structured-data-models 0.3.0, kumo-relational-client 1.0.2, kumo-relational-engine 1.0.2, kumo-connectors 1.0.2, torch 2.15.0, numpy 2.5.5, pandas 3.1.1, pyarrow 26.0.1, scikit-learn 1.9.1, statsmodels 0.15.0, antlr4-python3-runtime 4.13.2, duckdb 2.0.1, huggingface-hub 2.5.0, safetensors 0.8.0, pyg-lib 0.9.0.

## Claims

Status counts: mixed 17, refuted 10, untested 16, verified 80.

| Claim | Status | Level | Evidence | Scope or reason |
| --- | --- | --- | --- | --- |
| `api-cache` | verified | run-rw | K0-01 pass |  |
| `api-class-order` | verified | run-rw | K0-04 pass |  |
| `api-fit-predict` | verified | run | K0-10 pass |  |
| `api-one-frame` | refuted | judgment | K1-17 fail |  |
| `api-pql-grammar` | verified | run | K0-02 pass, K2-01 untested | K2-01 untested (needs nim) |
| `api-pql-health-first` | verified | run | K0-02 pass |  |
| `api-seeded-order-unsorted` | verified | run | K0-04 pass |  |
| `api-to-class-indices` | verified | doc | K1-00 pass |  |
| `cap-cards-current` | verified | run | K0-05 pass |  |
| `cost-linear-estimators` | verified | run-rw | K0-03 pass |  |
| `cost-one-core` | verified | run-rw | K0-03 pass |  |
| `cost-rss-platform` | verified | run | K0-03 pass |  |
| `ctx-attention-beats-random` | verified | run | K1-42 pass |  |
| `ctx-attention-finds-plants` | untested | run | K1-41 untested | K1-41: passes its rule, but q = 0.78 after Benjamini-Hochberg over 96 checks (two-sided p = 0.772, one-sample t, n = 10): inconclusive |
| `ctx-attention-rank-agrees` | mixed | run | K1-42 mixed | K1-42: mixed |
| `ctx-influence-finds-plants` | verified | run | K1-41 pass |  |
| `ctx-loo-misses-duplicates` | verified | run | K1-41 pass |  |
| `ctx-own-line-top` | mixed | run | K1-42 mixed | K1-42: mixed |
| `ctx-plant-moves` | verified | run | K1-41 pass |  |
| `fc-beats-ets` | refuted | judgment | K1-13 fail |  |
| `fc-beats-naive` | refuted | judgment | K1-13 fail |  |
| `fc-chronos-beats-ets` | verified | run | K1-21 pass |  |
| `fc-chronos-beats-kumo` | verified | run | K1-21 pass |  |
| `fc-chronos-beats-naive` | verified | run | K1-21 pass |  |
| `fc-chronos-lead-covariate` | verified | run | K1-22 pass, K1-29 pass |  |
| `fc-chronos2-bands` | untested | run | K1-22 untested | K1-22: passes its rule, but q = 0.59 after Benjamini-Hochberg over 96 checks (two-sided p = 0.565, one-sample t, n = 10): inconclusive |
| `fc-cross-channel` | verified | src | K1-13 pass |  |
| `fc-darr` | mixed | doc | K1-13 mixed | K1-13: mixed |
| `fc-lead-bands` | verified | run | K1-22 pass, K1-29 pass |  |
| `fc-lead-calendar-gated` | untested | run | K1-22 untested | K1-22: fails its rule, but q = 0.43 after Benjamini-Hochberg over 96 checks (two-sided p = 0.398, TOST, n = 10): inconclusive |
| `fc-lead-null-gated` | verified | run | K1-22 untested, K1-29 pass | K1-22 untested (passes its rule, but q = 0.293 after Benjamini-Hochberg over 96 checks (two-sided p = 0.25, TOST, n = 10): inconclusive) |
| `fc-lead-validated` | untested | run | K1-29 untested | K1-29: passes its rule, but q = 0.293 after Benjamini-Hochberg over 96 checks (two-sided p = 0.248, TOST, n = 10): inconclusive |
| `fc-lead-xcorr` | verified | run | K1-22 pass, K1-29 pass |  |
| `fc-mps` | verified | run | K0-08 pass, K0-08 pass |  |
| `fc-nan-zero` | refuted | run | K1-25 fail |  |
| `guards-tested` | verified | run | K0-07 pass |  |
| `leak-static-table` | verified | run (GBM) | K1-11 pass, K1-11 pass, K2-08 untested | K2-08 untested (needs nim) |
| `lim-pred-size` | verified | src | K0-05 pass |  |
| `lim-tabular-small-params` | verified | run | K0-05 pass |  |
| `mon-psi-detects` | verified | run | K1-26 pass |  |
| `mon-psi-naive-noisy` | verified | run | K1-26 pass |  |
| `mon-psi-null` | verified | run | K1-26 pass, K1-26 pass |  |
| `ops-airgap` | verified | judgment | K1-18 pass |  |
| `ops-macos-install` | verified | run | K0-01 pass, K1-00 pass |  |
| `ops-mps` | verified | run | K0-06 pass |  |
| `ops-mps-float64` | verified | run | K0-08 pass |  |
| `ops-pyg-lib` | verified | run | K1-15 pass, K1-15 pass |  |
| `ops-timesfm-licence` | verified | src | K0-05 pass |  |
| `pql-explain-one` | untested | src | K2-09 untested | K2-09: needs nim |
| `pql-indices-override` | untested | src | K2-03 untested | K2-03: needs nim |
| `pql-lag` | untested | src | K2-05 untested | K2-05: needs nim |
| `pql-mean-zero` | untested | src | K2-04 untested | K2-04: needs nim |
| `pql-neighbors` | untested | doc | K2-02 untested | K2-02: needs nim |
| `pql-output-columns` | untested | src | K2-01 untested | K2-01: needs nim |
| `pql-run-mode` | untested | doc | K2-02 untested | K2-02: needs nim |
| `pql-seed` | untested | src | K2-07 untested | K2-07: needs nim |
| `rel-estimators` | mixed | run | K1-32 mixed | K1-32: mixed |
| `rel-graph-offline` | verified | run | K0-01 pass |  |
| `rel-inprocess` | refuted | judgment | K1-15 fail, K1-32 fail, K1-32 fail |  |
| `rel-mps-fallback` | verified | run | K1-15 pass, K1-15 pass |  |
| `rel-neighbors` | mixed | run | K1-32 mixed, K1-32 mixed | K1-32: mixed; K1-32: mixed |
| `rel-sampler-asof` | verified | doc | K1-15 pass |  |
| `rel-sampler-cpu` | verified | run | K1-15 pass |  |
| `rel-vs-gbm` | mixed | run | K1-32 mixed | K1-32: mixed |
| `rep-curve-break` | mixed | run | K1-36 mixed, K1-36 pass | K1-36: mixed; K1-36: pass |
| `rep-insample-optimistic` | refuted | run | K1-27 fail |  |
| `rep-oof-honest` | verified | run | K1-27 pass |  |
| `rep-renders` | verified | run | K0-10 pass |  |
| `route-chronos-future` | verified | run-rw (shape only) | K1-14 pass |  |
| `route-forecast-512` | verified | run-rw | K0-01 pass |  |
| `route-forecast-nofuture` | verified | run-rw | K0-01 pass, K1-14 pass |  |
| `route-forecast-point` | verified | run-rw | K0-01 pass |  |
| `route-pql-unconditional` | untested | judgment | K2-06 untested | K2-06: needs nim |
| `skill-examples-run` | verified | run | K0-09 pass |  |
| `tab-context-break` | mixed | run | K1-36 mixed | K1-36: mixed |
| `tab-context-more` | verified | run | K1-09 pass, K1-36 pass |  |
| `tab-duplicates-any` | verified | run | K1-33 pass |  |
| `tab-duplicates-brier` | verified | run | K1-33 pass |  |
| `tab-duplicates-hurt` | verified | run | K1-12 pass, K1-34 pass |  |
| `tab-duplicates-vs-unique` | verified | run | K1-33 pass |  |
| `tab-estimators` | mixed | doc | K1-07 mixed | K1-07: mixed |
| `tab-estimators-outliers` | verified | run | K1-28 pass |  |
| `tab-golden-feature` | refuted | paper | K1-05 pass |  |
| `tab-growth-not-level` | verified | judgment | K1-02 pass |  |
| `tab-kink-ridge-ties` | untested | run | K1-19 untested | K1-19: fails its rule, but q = 0.718 after Benjamini-Hochberg over 96 checks (two-sided p = 0.696, TOST, n = 10): inconclusive |
| `tab-oversample-calibration` | refuted | judgment | K1-12 fail, K1-34 fail |  |
| `tab-panel-perline-kink-wins` | mixed | run | K1-30 mixed | K1-30: mixed |
| `tab-panel-vs-gbm` | verified | run | K1-30 pass |  |
| `tab-panel-vs-linear` | verified | judgment | K1-01 pass, K1-19 pass, K1-30 pass |  |
| `tab-panel-vs-linear-h4` | verified | run | K1-30 pass |  |
| `tab-panel-vs-perline` | verified | run | K1-30 pass |  |
| `tab-pooling` | verified | judgment | K1-03 pass |  |
| `tab-quantile-coverage` | verified | judgment | K1-06 pass, K1-06 untested, K1-30 pass, K1-30 untested | K1-06 untested (passes its rule, but q = 0.163 after Benjamini-Hochberg over 96 checks (two-sided p = 0.127, one-sample t, n = 10): inconclusive); K1-30 unteste |
| `tab-range-cap` | mixed | judgment | K1-23 fail, K1-23 pass | K1-23: fail; K1-23: pass |
| `tab-seed-moves-rows` | refuted | run | K1-24 fail |  |
| `tab-sensitivity-sign` | verified | judgment | K1-04 pass |  |
| `tab-sign-naive-null` | verified | run | K1-31 pass |  |
| `tab-sign-naive-null-group` | verified | run | K1-31 pass |  |
| `tab-sign-placebo-null` | mixed | run | K1-31 mixed | K1-31: mixed |
| `tab-sign-placebo-power` | verified | run | K1-31 pass |  |
| `tab-sign-shift-null` | verified | run | K1-39 pass |  |
| `tab-sign-shift-power` | verified | run | K1-39 pass |  |
| `tab-size` | verified | judgment | K1-08 untested, K1-37 pass | K1-08 untested (inconclusive: a better in 9/10 cells but /mean/ 0.000558 <= 2 se 0.000756; needs more cells) |
| `tab-size-medium` | verified | run | K1-37 pass |  |
| `tab-undersample-shift` | verified | judgment | K1-12 pass, K1-34 pass |  |
| `tab-vendor-vs-gbm` | verified | judgment | K1-10 pass, K1-34 pass |  |
| `ts-chronos-cov-beats-none` | verified | run | K1-43 pass |  |
| `ts-chronos-cov-beats-tab` | untested | run | K1-43 untested | K1-43: fails its rule, but q = 0.0554 after Benjamini-Hochberg over 96 checks (two-sided p = 0.0421, paired t, n = 10): inconclusive |
| `ts-chronos-cov-beats-tab-kink` | refuted | run | K1-44 fail |  |
| `ts-ridge-beats-tab-linear` | mixed | run | K1-43 mixed | K1-43: mixed |
| `ts-tab-beats-ets` | verified | run | K1-43 pass |  |
| `ts-tab-beats-ridge-kink` | mixed | run | K1-44 mixed | K1-44: mixed |
| `ts-tab-beats-snaive` | verified | run | K1-43 pass |  |
| `ts-tab-change-beats-level` | verified | run | K1-43 pass |  |
| `tune-query-optimism` | untested | run | K1-20 untested | K1-20: passes its rule, but q = 0.37 after Benjamini-Hochberg over 96 checks (two-sided p = 0.327, one-sample t, n = 10): inconclusive |
| `tune-validation-beats-default` | mixed | run | K1-20 mixed | K1-20: mixed |
| `xai-gradient-exact` | verified | run | K1-40 pass, K1-40 pass |  |
| `xai-gradient-far` | mixed | run | K1-40 mixed | K1-40: mixed |
| `xai-gradient-rank` | verified | judgment | K1-16 pass, K1-38 pass |  |
| `xai-gradient-size` | verified | run | K1-38 pass |  |
| `xai-signs-corrected` | mixed | run | K1-38 mixed | K1-38: mixed |
| `xai-signs-raw-flip` | verified | run | K1-38 pass |  |
| `xai-true-signs` | verified | run | K1-38 pass |  |

## Multiplicity control

`promote.py` gives each Phase-1 check with sampling error a one-sided p-value for its pass and its fail side from the per-cell values (paired t for beats and greater, two one-sided tests for within, a one-sample t, an exact binomial for yes/no cells or a sign test for every-cell rules on threshold), and a two-sided p = 2 min(p_pass, p_fail). Benjamini-Hochberg at q = 0.05 runs over the 96 checks in the family; a pass or a fail whose q is above 0.05 is untested (inconclusive). 34 of the 96 also pass Holm's family-wise rule at 0.05. Outside the family: Phase 0, all_true facts, one-cell checks and universal rules refuted by a counterexample. 10 outcome(s) changed:

| Claim | Experiment | Rule alone | Test | n | p | q (BH) |
| --- | --- | --- | --- | --- | --- | --- |
| `ctx-attention-finds-plants` | K1-41 | pass | one-sample t | 10 | 0.7721 | 0.7802 |
| `fc-chronos2-bands` | K1-22 | pass | one-sample t | 10 | 0.5655 | 0.5901 |
| `fc-lead-calendar-gated` | K1-22 | fail | TOST | 10 | 0.3983 | 0.4297 |
| `fc-lead-null-gated` | K1-22 | pass | TOST | 10 | 0.25 | 0.2926 |
| `fc-lead-validated` | K1-29 | pass | TOST | 10 | 0.2479 | 0.2926 |
| `tab-kink-ridge-ties` | K1-19 | fail | TOST | 10 | 0.6959 | 0.7183 |
| `tab-quantile-coverage` | K1-06 | pass | one-sample t | 10 | 0.1271 | 0.1627 |
| `tab-quantile-coverage` | K1-30 | pass | one-sample t | 10 | 0.9007 | 0.9007 |
| `ts-chronos-cov-beats-tab` | K1-43 | fail | paired t | 10 | 0.0421 | 0.05537 |
| `tune-query-optimism` | K1-20 | pass | one-sample t | 10 | 0.3272 | 0.3695 |

<details><summary>Every check in the family</summary>

| Claim | Experiment | Outcome | Test | n | p | q (BH) | Holm |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `ctx-loo-misses-duplicates` | K1-41 | pass | one-sample t | 10 | 1.416e-15 | 6.795e-14 | yes |
| `tab-range-cap` | K1-23 | pass | one-sample t | 10 | 1.226e-15 | 6.795e-14 | yes |
| `tab-undersample-shift` | K1-12 | pass | paired t | 10 | 3.884e-15 | 1.243e-13 | yes |
| `tab-estimators-outliers` | K1-28 | pass | paired t | 10 | 5.39e-15 | 1.294e-13 | yes |
| `tab-undersample-shift` | K1-34 | pass | paired t | 10 | 6.748e-15 | 1.296e-13 | yes |
| `tab-oversample-calibration` | K1-12 | fail | paired t | 10 | 1.194e-14 | 1.91e-13 | yes |
| `tab-oversample-calibration` | K1-34 | fail | paired t | 10 | 2.489e-14 | 3.414e-13 | yes |
| `mon-psi-naive-noisy` | K1-26 | pass | one-sample t | 10 | 3.097e-13 | 3.717e-12 | yes |
| `ctx-plant-moves` | K1-41 | pass | one-sample t | 10 | 7.145e-13 | 7.622e-12 | yes |
| `xai-gradient-size` | K1-38 | pass | one-sample t | 20 | 3.145e-12 | 3.019e-11 | yes |
| `tab-sign-naive-null` | K1-31 | pass | one-sample t | 30 | 1.863e-09 | 1.626e-08 | yes |
| `fc-lead-bands` | K1-22 | pass | paired t | 10 | 2.388e-08 | 1.91e-07 | yes |
| `tab-duplicates-hurt` | K1-12 | pass | paired t | 10 | 9.165e-08 | 6.768e-07 | yes |
| `fc-chronos-beats-kumo` | K1-21 | pass | paired t | 10 | 2.451e-07 | 1.681e-06 | yes |
| `tab-duplicates-hurt` | K1-34 | pass | paired t | 10 | 2.82e-07 | 1.805e-06 | yes |
| `tab-duplicates-vs-unique` | K1-33 | pass | paired t | 10 | 4.908e-07 | 2.945e-06 | yes |
| `xai-true-signs` | K1-38 | pass | one-sample t | 20 | 6.803e-07 | 3.842e-06 | yes |
| `fc-beats-ets` | K1-13 | fail | paired t | 10 | 8.837e-07 | 4.713e-06 | yes |
| `leak-static-table` | K1-11 | pass | paired t | 10 | 1.052e-06 | 5.048e-06 | yes |
| `ts-tab-beats-snaive` | K1-43 | pass | paired t | 10 | 1.018e-06 | 5.048e-06 | yes |
| `ts-chronos-cov-beats-none` | K1-43 | pass | paired t | 10 | 1.501e-06 | 6.861e-06 | yes |
| `xai-gradient-exact` | K1-40 | pass | sign test, every cell held | 20 | 1.907e-06 | 7.961e-06 | yes |
| `xai-gradient-exact` | K1-40 | pass | sign test, every cell held | 20 | 1.907e-06 | 7.961e-06 | yes |
| `tab-golden-feature` | K1-05 | pass | one-sample t | 9 | 2.574e-06 | 1.03e-05 | yes |
| `ts-tab-beats-ets` | K1-43 | pass | paired t | 10 | 1.36e-05 | 5.222e-05 | yes |
| `ctx-attention-beats-random` | K1-42 | pass | paired t | 10 | 2.155e-05 | 7.957e-05 | yes |
| `rep-oof-honest` | K1-27 | pass | one-sample t | 10 | 3.079e-05 | 0.0001095 | yes |
| `tab-sign-naive-null-group` | K1-31 | pass | one-sample t | 30 | 3.63e-05 | 0.0001244 | yes |
| `fc-chronos-beats-ets` | K1-21 | pass | paired t | 10 | 4.618e-05 | 0.0001529 | yes |
| `tab-sign-placebo-null` | K1-31 | mixed | one-sample t | 30 | 5.372e-05 | 0.0001719 | yes |
| `fc-chronos-beats-naive` | K1-21 | pass | paired t | 10 | 5.591e-05 | 0.0001731 | yes |
| `fc-lead-bands` | K1-29 | pass | paired t | 10 | 0.0002342 | 0.0007027 | yes |
| `fc-beats-naive` | K1-13 | fail | paired t | 10 | 0.0003725 | 0.001084 | yes |
| `tab-vendor-vs-gbm` | K1-10 | pass | TOST | 10 | 0.0007371 | 0.002081 | yes |
| `tab-quantile-coverage` | K1-06 | pass | one-sample t | 10 | 0.0009596 | 0.002632 | no |
| `ctx-influence-finds-plants` | K1-41 | pass | one-sample t | 10 | 0.001953 | 0.00436 | no |
| `fc-lead-null-gated` | K1-29 | pass | TOST | 10 | 0.001953 | 0.00436 | no |
| `mon-psi-detects` | K1-26 | pass | one-sample t | 10 | 0.001953 | 0.00436 | no |
| `rep-curve-break` | K1-36 | pass | exact binomial | 10 | 0.001953 | 0.00436 | no |
| `rep-insample-optimistic` | K1-27 | fail | one-sample t | 10 | 0.001906 | 0.00436 | no |
| `tab-panel-vs-linear` | K1-19 | pass | paired t | 10 | 0.001933 | 0.00436 | no |
| `tab-sensitivity-sign` | K1-04 | pass | sign test, every cell held | 10 | 0.001953 | 0.00436 | no |
| `ts-tab-change-beats-level` | K1-43 | pass | paired t | 10 | 0.001886 | 0.00436 | no |
| `tab-duplicates-any` | K1-33 | pass | paired t | 10 | 0.002299 | 0.005015 | no |
| `tab-sign-placebo-power` | K1-31 | pass | exact binomial | 30 | 0.002476 | 0.005057 | no |
| `tab-sign-shift-power` | K1-39 | pass | exact binomial | 30 | 0.002476 | 0.005057 | no |
| `tab-size` | K1-37 | pass | paired t | 30 | 0.002402 | 0.005057 | no |
| `fc-chronos-lead-covariate` | K1-22 | pass | paired t | 10 | 0.002574 | 0.005147 | no |
| `ts-chronos-cov-beats-tab-kink` | K1-44 | fail | paired t | 10 | 0.003037 | 0.00595 | no |
| `xai-signs-raw-flip` | K1-38 | pass | one-sample t | 17 | 0.003226 | 0.006193 | no |
| `tab-growth-not-level` | K1-02 | pass | paired t | 10 | 0.003322 | 0.006253 | no |
| `tab-panel-vs-linear-h4` | K1-30 | pass | paired t | 10 | 0.003556 | 0.006565 | no |
| `mon-psi-null` | K1-26 | pass | one-sample t | 10 | 0.004647 | 0.008417 | no |
| `xai-gradient-rank` | K1-38 | pass | exact binomial | 20 | 0.006342 | 0.01128 | no |
| `tab-duplicates-brier` | K1-33 | pass | paired t | 10 | 0.006551 | 0.01143 | no |
| `tab-vendor-vs-gbm` | K1-34 | pass | TOST | 10 | 0.007141 | 0.01224 | no |
| `tab-quantile-coverage` | K1-30 | pass | one-sample t | 10 | 0.008882 | 0.01496 | no |
| `tab-panel-vs-perline` | K1-30 | pass | paired t | 10 | 0.01028 | 0.01702 | no |
| `fc-chronos-lead-covariate` | K1-29 | pass | paired t | 10 | 0.01145 | 0.01835 | no |
| `tab-sign-shift-null` | K1-39 | pass | one-sample t | 30 | 0.01165 | 0.01835 | no |
| `tab-size-medium` | K1-37 | pass | paired t | 30 | 0.01166 | 0.01835 | no |
| `tab-panel-vs-gbm` | K1-30 | pass | paired t | 10 | 0.01227 | 0.0187 | no |
| `tab-panel-vs-linear` | K1-30 | pass | paired t | 10 | 0.0121 | 0.0187 | no |
| `ctx-attention-rank-agrees` | K1-42 | mixed | one-sample t | 10 | 0.01281 | 0.01922 | no |
| `tab-pooling` | K1-03 | pass | paired t | 10 | 0.01392 | 0.02055 | no |
| `rel-inprocess` | K1-32 | fail | paired t | 5 | 0.01711 | 0.02489 | no |
| `tab-panel-vs-linear` | K1-01 | pass | paired t | 10 | 0.02198 | 0.03149 | no |
| `tab-context-more` | K1-09 | pass | paired t | 10 | 0.0273 | 0.03798 | no |
| `tab-context-more` | K1-36 | pass | paired t | 10 | 0.0273 | 0.03798 | no |
| `mon-psi-null` | K1-26 | pass | one-sample t | 10 | 0.0294 | 0.04032 | no |
| `rel-inprocess` | K1-32 | fail | paired t | 5 | 0.03361 | 0.04544 | no |
| `rel-inprocess` | K1-15 | fail | paired t | 3 | 0.03626 | 0.04834 | no |
| `ts-chronos-cov-beats-tab` | K1-43 | untested | paired t | 10 | 0.0421 | 0.05537 | no |
| `ctx-own-line-top` | K1-42 | mixed | one-sample t | 10 | 0.07313 | 0.09487 | no |
| `tab-quantile-coverage` | K1-06 | untested | one-sample t | 10 | 0.1271 | 0.1627 | no |
| `tab-size` | K1-08 | untested | paired t | 10 | 0.1736 | 0.2193 | no |
| `tab-context-break` | K1-36 | mixed | paired t | 10 | 0.1785 | 0.2225 | no |
| `rel-estimators` | K1-32 | mixed | paired t | 5 | 0.2194 | 0.2701 | no |
| `ts-tab-beats-ridge-kink` | K1-44 | mixed | paired t | 10 | 0.2313 | 0.2811 | no |
| `rel-neighbors` | K1-32 | mixed | paired t | 5 | 0.2376 | 0.2851 | no |
| `fc-lead-null-gated` | K1-22 | untested | TOST | 10 | 0.25 | 0.2926 | no |
| `fc-lead-validated` | K1-29 | untested | TOST | 10 | 0.2479 | 0.2926 | no |
| `ts-ridge-beats-tab-linear` | K1-43 | mixed | paired t | 10 | 0.283 | 0.3273 | no |
| `tune-validation-beats-default` | K1-20 | mixed | paired t | 10 | 0.3122 | 0.3568 | no |
| `tune-query-optimism` | K1-20 | untested | one-sample t | 10 | 0.3272 | 0.3695 | no |
| `tab-panel-perline-kink-wins` | K1-30 | mixed | paired t | 10 | 0.3458 | 0.386 | no |
| `rel-neighbors` | K1-32 | mixed | paired t | 5 | 0.369 | 0.4026 | no |
| `tab-estimators` | K1-07 | mixed | paired t | 10 | 0.369 | 0.4026 | no |
| `fc-lead-calendar-gated` | K1-22 | untested | TOST | 10 | 0.3983 | 0.4297 | no |
| `fc-darr` | K1-13 | mixed | paired t | 10 | 0.5012 | 0.5346 | no |
| `rel-vs-gbm` | K1-32 | mixed | paired t | 5 | 0.5425 | 0.5723 | no |
| `fc-chronos2-bands` | K1-22 | untested | one-sample t | 10 | 0.5655 | 0.5901 | no |
| `tab-kink-ridge-ties` | K1-19 | untested | TOST | 10 | 0.6959 | 0.7183 | no |
| `rep-curve-break` | K1-36 | mixed | exact binomial | 10 | 0.7539 | 0.7699 | no |
| `ctx-attention-finds-plants` | K1-41 | untested | one-sample t | 10 | 0.7721 | 0.7802 | no |
| `tab-quantile-coverage` | K1-30 | untested | one-sample t | 10 | 0.9007 | 0.9007 | no |

</details>

## First pass against full pass

The first pass runs 3 seeds with the small model; the full pass every seed at the specified size. Checks whose verdict changed between them:

| Claim | Experiment | First pass | Full pass |
| --- | --- | --- | --- |
| `ctx-attention-finds-plants` | K1-41 | verified | untested |
| `tab-estimators` | K1-07 | verified | mixed |
| `tab-growth-not-level` | K1-02 | untested | verified |
| `tab-panel-vs-linear` | K1-01 | mixed | verified |
| `tab-pooling` | K1-03 | mixed | verified |
| `tab-quantile-coverage` | K1-06 | verified | untested |
| `tab-size` | K1-08 | mixed | untested |
| `ts-chronos-cov-beats-tab` | K1-43 | mixed | untested |
| `ts-chronos-cov-beats-tab-kink` | K1-44 | mixed | refuted |

## Experiments

### K0-01: Does the reference check reproduce (8 contracts, part A baselines)?

Pass `full`, 1 cell(s), spec `0a0ebbfd43db`. Mean over cells (sd):

- `B1`: pass 1
- `B2`: pass 1
- `B3`: pass 1
- `B4`: pass 1
- `B5`: pass 1
- `B6`: pass 1
- `B7`: pass 1
- `C1`: pass 1
- `summary`: all_passed 1; part_a_exact 1; exit_code 0

### K0-02: Do the 8 reference queries parse and the 2 malformed ones fail?

Pass `full`, 1 cell(s), spec `a43e039a4699`. Mean over cells (sd):

- `parser`: all_expected 1; identical_to_expected 1; exit_code 0
- `client_health_first`: health_first 1; same_error_for_both 1

### K0-03: One-core cost structure: estimators linear, large 3-7x small, RSS within 25%

Pass `full`, 1 cell(s), spec `a07d13a7bfc2`. Mean over cells (sd):

- `structure`: est8_over_est1_small 8.14; est8_over_est1_large 7.81; machine_loaded 0; estimators_linear 1; size_ratio_ok 1; rss_outside_25pct_any 1; rss_rows_outside_25pct 4; panel_scale_minutes_under_3gb 1; cores 15

### K0-04: Is the class column order unstable without a seed and constant with one?

Pass `full`, 2 cell(s), spec `cd94a76c0c19`. Mean over cells (sd):

- `order`: unseeded_orders_distinct 2 (0); seeded_orders_distinct 1 (0); unstable_unseeded_stable_seeded 1 (0); seeded_not_sorted 1 (0)

### K0-05: Do the capability cards regenerate, and how do they differ from the brief?

Pass `full`, 1 cell(s), spec `2b3ed58d1779`. Mean over cells (sd):

- `cards`: current 1; pred_size_1000_200 1; timesfm_needs_licence 1; small_params 2.847e+07; small_params_28_47m 1

### K0-06: Does Kumo Tabular run on Apple MPS, and does its score match CPU?

Pass `full`, 1 cell(s), spec `b6e3da894f2f`. Mean over cells (sd):

- `mps_vs_cpu`: mps_runs 1; cpu_seconds 20.42; mps_seconds 1.93; speedup 10.58; rmse_rel_diff 5.268e-05; max_abs_diff_q500 0.004066; mps_matches_cpu 1

### K0-07: Do the guard unit tests pass (each guard fires on its planted trap; overrides are logged)?

Pass `full`, 1 cell(s), spec `72fcbaa85f79`. Mean over cells (sd):

- `unittest`: all_passed 1; tests_ok 54

### K0-08: Does TableTensor.from_pandas fail on Apple MPS for float64 categorical values, and does a float32 cast fix it?

Pass `full`, 1 cell(s), spec `bb8dc2870fe4`. Mean over cells (sd):

- `float64_on_mps`: direct_fails 1; moved_fails 1; float32_cast_works 1; float32_mae 41.05; cpu_mae 41.27; trap_and_fix 1
- `forecast_on_mps`: kumo_forecast_mps_float64_error 1; chronos2_mps_matches_cpu 1

### K0-09: Does every script in skills/kumo/examples run to the end on this machine, and what does it print?

Pass `full`, 1 cell(s), spec `5e7e197ce5dc`. Mean over cells (sd):

- `examples`: all_ok 1; scripts_run 5

### K0-10: Does fit() + predict() equal one forward pass, and does report.write render a complete, error-free page for every model family?

Pass `full`, 1 cell(s), spec `3d883859af89`. Mean over cells (sd):

- `parity`: diff_regression 6.676e-06; diff_classification 5.364e-07; diff_chronos2 0; max_diff 6.676e-06
- `renders`: all_ok 1; tour_skipped 0

### K1-00: Is the install sound? Nvidia quickstart numbers

Pass `full`, 1 cell(s), spec `2624b0a4ac82`. Mean over cells (sd):

- `breast_cancer`: seconds 8.308; accuracy 0.974; nvidia_accuracy 0.974; query_rows 269; used_to_class_indices 1
- `diabetes`: seconds 1.166; mae 41.05; nvidia_mae 41.23; query_rows 142
- `summary`: smoke_pass 1; accuracy 0.974; mae 41.05; mae_rel_diff -0.0043

### K1-01: Does pooled Kumo Tabular beat a linear baseline on the macro panel?

Pass `full`, 10 cell(s), spec `b9d036d0635f`. Mean over cells (sd):

- `kumo`: seconds 5.88 (2.948); rmse_y 0.02811 (0.002251); coverage_90 0.9255 (0.01702); coverage_50 0.5214 (0.04015); peak_rss_gb 0.686 (0)
- `ridge_linear`: rmse_y 0.0351 (0.007997)
- `ridge_with_kink`: rmse_y 0.02802 (0.001809)
- `oracle`: rmse_y 0.02534 (0.001169)

### K1-02: Growth target or level target?

Pass `full`, 10 cell(s), spec `69e0a026a810`. Mean over cells (sd):

- `growth`: seconds 6.156 (4.023); rmse_y 0.02811 (0.002251)
- `level`: guard_fired 0.9 (0.3162); level_outside_context_share 0.1031 (0.04216); seconds 4.787 (3.011); rmse_y 0.04424 (0.01351); rmse_level 0.04424 (0.01351)

### K1-03: Pool the lines or one context per line?

Pass `full`, 10 cell(s), spec `3420168da3a5`. Mean over cells (sd):

- `pooled`: seconds 13.44 (9.616); rmse_y 0.02811 (0.002251)
- `split`: seconds 55.59 (39.56); rmse_y 0.029 (0.001966)

### K1-04: Does a shocked driver move the forecast with the true sign?

Pass `full`, 10 cell(s), spec `e266e3289a2f`. Mean over cells (sd):

- `kumo`: seconds 12.75 (4.316); sign_share 1 (0); sign_share_gdp 1 (0); sign_share_vol 1 (0); slope_rel_err_b 0.5385 (0.8912); slope_rel_err_d 0.3645 (0.2924); b_hat_mean 1.753 (0.3584); b_true_mean 1.944 (0.3657); d_hat_mean 0.8557 (0.4443)

### K1-05: Does an added decisive feature close the gap to the oracle?

Pass `full`, 10 cell(s), spec `80e63c80b2ee`. Mean over cells (sd):

- `plain`: seconds 10.69 (4.276); rmse_y 0.02811 (0.002251); gap_to_oracle 0.002768 (0.002298)
- `golden`: seconds 5.946 (1.757); rmse_y 0.02553 (0.001052); gap_to_oracle 0.0001877 (0.0002855); gap_closed_share 0.9331 (0.1109)

### K1-06: Do the quantile bands cover at their nominal rate?

Pass `full`, 10 cell(s), spec `9bb87b59c9ff`. Mean over cells (sd):

- `kumo`: seconds 9.721 (5.264); rmse_y 0.02811 (0.002251); coverage_90 0.9255 (0.01702); coverage_50 0.5214 (0.04015); peak_rss_gb 0.686 (0); coverage_90_abs_err 0.02635 (0.01554); coverage_50_abs_err 0.03906 (0.02058)

### K1-07: Ensemble size curve

Pass `full`, 10 cell(s), spec `685f515cc2de`. Mean over cells (sd):

- `est_1`: seconds 1.347 (0.8456); rmse_y 0.02786 (0.001859)
- `est_2`: seconds 2.562 (1.849); rmse_y 0.02795 (0.002014)
- `est_4`: seconds 4.264 (2.485); rmse_y 0.02805 (0.002112)
- `est_8`: seconds 8.167 (4.502); rmse_y 0.02811 (0.002251)
- `est_16`: seconds 19 (9.188); rmse_y 0.02808 (0.002194)

### K1-08: Model size: small, medium, large

Pass `full`, 10 cell(s), spec `9580791eee3f`. Mean over cells (sd):

- `small`: seconds 2.209 (1.557); rmse_y 0.02867 (0.003055); process_peak_rss_gb 0.686 (0); parameters 2.847e+07 (0)
- `medium`: seconds 5.166 (2.52); rmse_y 0.02812 (0.002316); process_peak_rss_gb 0.686 (0); parameters 6.249e+07 (0)
- `large`: seconds 5.621 (2.612); rmse_y 0.02811 (0.002251); process_peak_rss_gb 0.686 (0); parameters 2.157e+08 (0)

### K1-09: Context size curve: last 10, 25, 50, 84 quarters per line

Pass `full`, 10 cell(s), spec `72869d7aaa97`. Mean over cells (sd):

- `last_10`: seconds 6.297 (5.544); rmse_y 0.03676 (0.01039); context_rows 120 (0)
- `last_25`: seconds 6.955 (5.807); rmse_y 0.03505 (0.009774); context_rows 300 (0)
- `last_50`: seconds 15.02 (19.89); rmse_y 0.0307 (0.004899); context_rows 600 (0)
- `last_84`: seconds 13.71 (7.525); rmse_y 0.02811 (0.002251); context_rows 1008 (0)

### K1-10: Vendors, flat: Kumo Tabular on as-of features against the GBM baseline

Pass `full`, 10 cell(s), spec `26c216fd3864`. Mean over cells (sd):

- `kumo`: seconds 278.8 (98.77); base_rate 0.08057 (0.008178); auroc 0.764 (0.02159); pr_auc 0.3214 (0.03831); lift_top_decile 3.708 (0.2915); n_context 1.8e+04 (0.527); n_query 3000 (0.3162)
- `gbm`: base_rate 0.08057 (0.008178); auroc 0.7538 (0.01752); pr_auc 0.2978 (0.03456); lift_top_decile 3.45 (0.2921); n_train 1.8e+04 (0.527); n_test 3000 (0.3162)

### K1-11: Leak trap: an undated current_risk_rating column

Pass `full`, 10 cell(s), spec `a0ff69e3f6c0`. Mean over cells (sd):

- `clean`: guard_fired 0 (0); seconds 185.5 (93.25); base_rate 0.08057 (0.008178); auroc 0.764 (0.02159); pr_auc 0.3214 (0.03831); lift_top_decile 3.708 (0.2915)
- `leaking`: guard_fired 1 (0); seconds 239.8 (160.3); base_rate 0.08057 (0.008178); auroc 0.8535 (0.01324); pr_auc 0.4052 (0.03747); lift_top_decile 4.632 (0.215); auroc_inflation 0.08947 (0.01079)

### K1-12: Oversampled positives in the context

Pass `full`, 10 cell(s), spec `ee96d4bf711f`. Mean over cells (sd):

- `natural`: seconds 154.3 (54.22); base_rate 0.08057 (0.008178); auroc 0.7635 (0.02151); pr_auc 0.3204 (0.0388); lift_top_decile 3.708 (0.288); context_positive_share 0.0816 (0.003662); mean_pred 0.0837 (0.003616); brier 0.06463 (0.005073); brier_isotonic 0.06513 (0.005136)
- `oversampled`: seconds 284.4 (112.4); base_rate 0.08057 (0.008178); auroc 0.661 (0.02728); pr_auc 0.1999 (0.0348); lift_top_decile 2.574 (0.3839); context_positive_share 0.3 (1.103e-05); mean_pred 0.004083 (0.0009567); brier 0.0787 (0.007862); brier_isotonic 0.07068 (0.006075)
- `undersampled`: seconds 39.61 (17.31); base_rate 0.08057 (0.008178); auroc 0.7637 (0.02167); pr_auc 0.3203 (0.03701); lift_top_decile 3.73 (0.303); context_positive_share 0.3 (1.646e-05); mean_pred 0.2564 (0.002954); brier 0.1053 (0.003444); brier_isotonic 0.06494 (0.00513)

### K1-13: Kumo Forecast on a long weekly series: retrieval and cross-channel

Pass `full`, 10 cell(s), spec `343fcef34f42`. Mean over cells (sd):

- `alpha_1.0`: retrieval_guard_ok 1 (0); mase 1.681 (0.2436); seconds 3.507 (1.108)
- `alpha_0.7`: retrieval_guard_ok 1 (0); mase 1.669 (0.209); seconds 7.557 (2.388)
- `alpha_0.4`: retrieval_guard_ok 1 (0); mase 1.739 (0.1912); seconds 7.294 (2.247)
- `alpha_1.0_nocc`: retrieval_guard_ok 1 (0); mase 1.783 (0.2468); seconds 3.4 (1.097)
- `alpha_0.7_nocc`: retrieval_guard_ok 1 (0); mase 1.669 (0.2157); seconds 7.396 (2.148)
- `seasonal_naive`: mase 1.168 (0.2477)
- `ets`: mase 0.9511 (0.1862); seconds 1.818 (0.5527)
- `covariate_probe`: max_diff_cross_channel_on 0.5567 (0.2185); max_diff_cross_channel_off 0 (0); matters_only_with_cross_channel 1 (0)

### K1-14: Does a scenario path move the forecast?

Pass `full`, 10 cell(s), spec `f113ea1dcf11`. Mean over cells (sd):

- `chronos2`: mean_shift_after_lead 4.891 (0.9056); expected_shift 4.487 (0.2798); moved_true_direction 1 (0); shift_share_of_expected 1.088 (0.1814)
- `kumo_forecast`: max_abs_shift 0 (0); expected_shift 4.487 (0.2798); unmoved 1 (0)

### K1-15: In-process Kumo Relational with related tables against flat Kumo Tabular

Pass `full`, 3 cell(s), spec `e4d835cd4a8a`. Mean over cells (sd):

- `flat_tabular`: seconds 95.09 (66.68); base_rate 0.07733 (0.01129); auroc 0.7604 (0.009445); pr_auc 0.3078 (0.03144); lift_top_decile 3.684 (0.3169); n_context 9000 (0.5774)
- `relational`: sampler_requires_cpu 1 (0); pyg_lib_not_declared 1 (0); sampler_needs_pyg_lib 1 (0); mps_no_fallback_ok 0 (0); mps_fallback_ok 1 (0); mps_forward_op_missing 1 (0); mps_fallback_works 1 (0); query_related_rows_incidents 3144 (57); query_related_rows_spend 8.033e+04 (283.2)

### K1-16: Do gradient attributions rank true drivers above noise columns?

Pass `full`, 3 cell(s), spec `0989a436a53f`. Mean over cells (sd):

- `kumo`: seconds 24.16 (1.309); noise_below_gdp_g 1 (0); gdp_g_rank 2 (1); best_noise_rank 8.667 (0.5774)

### K1-17: Context and query encoded together or separately?

Pass `full`, 10 cell(s), spec `5e022c80bbeb`. Mean over cells (sd):

- `one_frame`: seconds 9.567 (4.399); rmse_y 0.02811 (0.002251)
- `two_frames`: seconds 7.815 (5.705); rmse_y 0.02811 (0.002251)
- `encoding_probe`: max_abs_diff_all_lines 0 (0); max_abs_diff_subset 0 (0); max_abs_diff_one_line 0 (0); max_abs_diff_unseen_line 0 (0); max_abs_diff_any 0 (0)

### K1-18: Do the models load with HF_HUB_OFFLINE=1 from a seeded cache?

Pass `full`, 1 cell(s), spec `b641bde5fc9a`. Mean over cells (sd):

- `offline`: all_loaded 1

### K1-19: Replication of K1-01 on fresh seeds: does pooled Kumo Tabular beat a linear ridge, and does a ridge given the true kink match it?

Pass `full`, 10 cell(s), spec `b3cfb99d88c7`. Mean over cells (sd):

- `kumo`: seconds 19.23 (17.43); rmse_y 0.03151 (0.005779); coverage_90 0.9375 (0.02223); coverage_50 0.5214 (0.02448); peak_rss_gb 0.594 (0)
- `ridge_linear`: rmse_y 0.04337 (0.01177)
- `ridge_with_kink`: rmse_y 0.02983 (0.002732)
- `oracle`: rmse_y 0.02455 (0.001247)

### K1-20: Tuning protocol on the panel: does the setting picked on a validation block (size, num_estimators, context length) beat the default on the test block, and how much would picking on the query rows flatter the score?

Pass `full`, 10 cell(s), spec `524ffd471666`. Mean over cells (sd):

- `validation`: seconds 2.885 (0.2801); validation_rows 192 (0)
- `default`: seconds 0.2322 (0.001687); rmse_y 0.02752 (0.002855)
- `tuned`: seconds 0.3981 (0.3273); rmse_y 0.02924 (0.00675); pick_is_default 0.2 (0.4216); validation_rmse_of_pick 0.0265 (0.001609)
- `query_tuned`: seconds 3.016 (0.04602); rmse_y 0.02732 (0.002913); optimism_pct 4.503 (10.69); validation_pick_is_test_best 0.3 (0.483)

### K1-21: One long weekly series: does Chronos-2 (no covariates) beat Kumo Forecast, a seasonal-naive forecast and ETS on MASE over the K1-13 rolling origins?

Pass `full`, 10 cell(s), spec `14c40483c531`. Mean over cells (sd):

- `chronos2`: mase 0.8017 (0.163); seconds 0.1812 (0.00983)
- `kumo_forecast`: mase 1.681 (0.2436); seconds 0.7055 (0.04135)
- `seasonal_naive`: mase 1.168 (0.2477); seconds 0 (0)
- `ets`: mase 0.9511 (0.1862); seconds 0.6747 (0.1133)

### K1-22: One long weekly series with a past covariate and no future path for it: does Chronos-2 with the covariate shifted by the lead found on the history (tools/forecast.py: chronos2_lead) beat Chronos-2 alone on MASE over the K1-13 rolling origins, does the same tool leave out an unrelated covariate and one that only shares the series' calendar, and do its bands hold their coverage after the lead?

Pass `full`, 10 cell(s), spec `1cee22c3b444`. Mean over cells (sd):

- `chronos2`: seconds 0.1103 (0.05929); mase 0.8017 (0.163); cover90 0.8635 (0.07135); cover90_after 0.8444 (0.0812); cover90_after_gap 0.07333 (0.06362); cover50 0.425 (0.07623)
- `chronos2_lead`: seconds 1.192 (0.009942); mase 0.6833 (0.138); cover90 0.8269 (0.066); cover90_after 0.8 (0.09912); cover90_after_gap 0.1144 (0.0799); cover50 0.4212 (0.07034); used_share 1 (0); lead_found 1 (0)
- `chronos2_lead_median`: seconds 0.2131 (0.006773); mase 0.684 (0.1371); cover90 0.6683 (0.06268); cover90_after 0.5833 (0.08857); cover90_after_gap 0.3167 (0.08857); cover50 0.3106 (0.05911); used_share 1 (0); lead_found 1 (0)
- `chronos2_oracle`: seconds 0.1084 (0.003026); mase 0.5329 (0.08158); cover90 0.799 (0.05077); cover90_after 0.7625 (0.05725); cover90_after_gap 0.1375 (0.05725); cover50 0.3827 (0.04771)
- `null_lead`: seconds 0.1032 (0.004917); mase 0.8106 (0.1712); cover90 0.8558 (0.07838); cover90_after 0.8333 (0.0919); cover90_after_gap 0.08444 (0.07389); cover50 0.426 (0.07531); used_share 0.1 (0.3162); lead_found 0 (0)
- `calendar_null_lead`: seconds 0.1165 (0.002915); mase 0.8404 (0.1912); cover90 0.8337 (0.06693); cover90_after 0.8125 (0.07386); cover90_after_gap 0.09972 (0.05397); cover50 0.4202 (0.08235); used_share 1 (0); lead_found 0 (0)
- `seasonal_naive`: mase 1.168 (0.2477)

### K1-23: Does Kumo Tabular's response to a linear driver hold beyond the context's range, and does the feature_range guard fire there?

Pass `full`, 10 cell(s), spec `6a809154e15d`. Mean over cells (sd):

- `inside`: ratio_inside 1.007 (0.008649); inside_err 0.009214 (0.006502); seconds 0.1705 (0.02099)
- `beyond`: ratio_beyond_1 0.9652 (0.06953); ratio_beyond_2 0.6627 (0.08374); ratio_beyond_4 0.3139 (0.04926); guard_fires 1 (0); seconds 0.168 (0.001054)

### K1-24: Without a fixed seed, how far do single-row Kumo Tabular regression predictions move between runs?

Pass `full`, 10 cell(s), spec `6ceb2eb5f1de`. Mean over cells (sd):

- `seeds`: seconds 0.685 (0.005121); row_max_over_rmse 0.09303 (0.03754); row_mean_over_rmse 0.01699 (0.003513); row_max 0.04707 (0.01826); rmse_seed0 0.5103 (0.01915); score_sd 0.0008361 (0.0004976)

### K1-25: What does one missing value in the history do to Kumo Forecast's forecast, against Chronos-2?

Pass `full`, 10 cell(s), spec `2a01b90cda1e`. Mean over cells (sd):

- `kumo_nan`: seconds 0.4013 (0.0228); shift_rel 0.05615 (0.008556); shift_abs 6.615 (1.019); guard_fires 1 (0)
- `chronos_nan`: seconds 0.0437 (0.001059); shift_rel 0.002438 (0.001483); shift_abs 0.2874 (0.1752)

### K1-26: How often does report.monitor alert on batches drawn from the reference distribution, and does it catch a planted shift?

Pass `full`, 10 cell(s), spec `1916dceea624`. Mean over cells (sd):

- `clean`: false_alarm_100 0.0125 (0.006346); false_alarm_500 0 (0); false_alarm_2000 0 (0); seconds 0.5865 (0.01554); false_alarm_max 0.0125 (0.006346)
- `shifted`: detect_mean_shift 1 (0); detect_cat_shift 0.753 (0.1261); seconds 0.163 (0.004082)
- `naive_psi`: false_alarm_100 0.8745 (0.0337); seconds 0.1372 (0.00391)
- `small_ref`: seconds 0.1655 (0.005836); false_alarm_300 0.011 (0.01101)

### K1-27: Is the report's out-of-fold error an honest estimate of the error on fresh rows, and how optimistic is scoring the context rows?

Pass `full`, 10 cell(s), spec `9950f2e1b6c5`. Mean over cells (sd):

- `report`: seconds 3.995 (0.2454); oof_mae 0.2551 (0.01117); test_mae 0.2527 (0.006057); oof_gap 0.04347 (0.04389); oof_cover80 0.8015 (0.009637); test_cover80 0.8011 (0.02754); gbm_oof_mae 0.3568 (0.02361); ridge_oof_mae 0.8037 (0.02259)
- `insample`: seconds 0.0968 (0.001033); insample_mae 0.2229 (0.01111); insample_over_test 0.8833 (0.06084)

### K1-28: With a few extreme values in one driver, does Kumo Tabular with 4 estimators beat 1 estimator?

Pass `full`, 10 cell(s), spec `f012640ac078`. Mean over cells (sd):

- `est1`: seconds 0.1316 (0.00135); rmse 2.077 (0.0605)
- `est4`: seconds 0.4897 (0.01977); rmse 0.7218 (0.02104)
- `clean1`: seconds 0.1319 (0.0009944); rmse 0.5092 (0.01456)

### K1-29: The shipped chronos2_lead (lead() gate, then validation on the last 3 origins of the history, then y mixed over 10 quantile paths of the covariate) on fresh seeds: does it still use a leading covariate, leave out an unrelated one and one that only shares the calendar, and hold its bands better than the plug-in path?

Pass `full`, 10 cell(s), spec `fadcedcff000`. Mean over cells (sd):

- `chronos2`: seconds 0.1032 (0.02946); mase 0.692 (0.06612); cover90 0.8933 (0.03406); cover90_after 0.8708 (0.04988); cover90_after_gap 0.04028 (0.04039); cover50 0.5087 (0.0487)
- `chronos2_lead`: seconds 1.743 (0.3881); mase 0.6304 (0.07295); cover90 0.8654 (0.04395); cover90_after 0.8417 (0.04685); cover90_after_gap 0.06222 (0.04091); cover50 0.4788 (0.06871); used_share 0.6875 (0.3548); lead_found 0.5 (0.527); lag_found 1 (0)
- `chronos2_lead_median`: seconds 1.057 (0.04272); mase 0.6306 (0.07403); cover90 0.774 (0.06982); cover90_after 0.7153 (0.09334); cover90_after_gap 0.1881 (0.08563); cover50 0.4019 (0.08042); used_share 0.6875 (0.3548); lead_found 0.5 (0.527); lag_found 1 (0)
- `null_lead`: seconds 0.099 (0.002749); mase 0.692 (0.06612); cover90 0.8933 (0.03406); cover90_after 0.8708 (0.04988); cover90_after_gap 0.04028 (0.04039); cover50 0.5087 (0.0487); used_share 0 (0); lead_found 0 (0); lag_found 0.1 (0.3162)
- `calendar_null_lead`: seconds 0.7072 (0.006033); mase 0.7052 (0.07834); cover90 0.8894 (0.03339); cover90_after 0.8681 (0.05248); cover90_after_gap 0.04528 (0.04013); cover50 0.4981 (0.04814); used_share 0.2875 (0.2704); lead_found 0 (0); lag_found 0 (0)
- `seasonal_naive`: mase 0.9783 (0.1411)
- `chronos2_lead_novalidate`: seconds 1.205 (0.008934); mase 0.6126 (0.06412); cover90 0.8442 (0.03732); cover90_after 0.8208 (0.04831); cover90_after_gap 0.07972 (0.04729); cover50 0.4596 (0.06212); used_share 1 (0); lead_found 1 (0); lag_found 1 (0)

### K1-30: Panel baselines that can represent the generator: does pooled Kumo Tabular beat a ridge fitted per line and a pooled gradient-boosting model, and the pooled ridge on the first 4 test quarters (no teacher forcing)? Do K1-01's and K1-06's claims hold at the wrapper defaults (1 estimator)?

Pass `full`, 10 cell(s), spec `09cd44c8db69`. Mean over cells (sd):

- `kumo`: seconds 5.193 (1.445); rmse_y 0.02777 (0.003587); rmse_h4 0.02708 (0.002782); rmse_h5_16 0.02787 (0.004718); coverage_90 0.9271 (0.01964); coverage_50 0.5437 (0.02383); coverage_90_abs_err 0.03 (0.01417); coverage_50_abs_err 0.04375 (0.02383)
- `kumo_default`: seconds 0.8943 (0.436); rmse_y 0.02752 (0.002855); rmse_h4 0.0273 (0.002535); rmse_h5_16 0.02749 (0.003837); coverage_90 0.9292 (0.02306); coverage_50 0.5448 (0.03305); coverage_90_abs_err 0.03312 (0.01605); coverage_50_abs_err 0.04896 (0.02566)
- `ridge_linear`: rmse_y 0.03963 (0.01454); rmse_h4 0.03257 (0.0036); rmse_h5_16 0.04118 (0.0181)
- `ridge_with_kink`: rmse_y 0.02908 (0.004451); rmse_h4 0.02804 (0.002759); rmse_h5_16 0.0293 (0.005625)
- `ridge_per_line`: rmse_y 0.03944 (0.014); rmse_h4 0.03273 (0.00442); rmse_h5_16 0.04071 (0.01792)
- `ridge_per_line_kink`: rmse_y 0.02678 (0.00163); rmse_h4 0.02763 (0.003063); rmse_h5_16 0.02642 (0.002154)
- `gbm`: rmse_y 0.03346 (0.008334); rmse_h4 0.02932 (0.004339); rmse_h5_16 0.03431 (0.01088)
- `oracle`: rmse_y 0.02461 (0.000947); rmse_h4 0.02574 (0.002747); rmse_h5_16 0.02416 (0.001303)

### K1-31: Does sign_check's placebo band (the same shock in 19 contexts with the driver's column shuffled; pass only at permutation p <= 0.05) stop zero-effect drivers from passing, and does the true driver still pass?

Pass `full`, 30 cell(s), spec `0e10b6d0f5e3`. Mean over cells (sd):

- `true_driver`: seconds 12.2 (7.122); pass_naive 1 (0); pass_placebo 1 (0); pass_naive_group 1 (0); pass_placebo_group 1 (0); p_placebo 0.05 (0); mean_delta 0.002666 (0.006574); share_group 0.9972 (0.01521); shock 0.001347 (0.003131)
- `null_drivers`: rate_10y_p_up 0.4933 (0.4374); rate_10y_p_down 0.5567 (0.4374); rate_10y_mean_delta -4.649e-05 (0.0005334); rate_10y_shocked_outside_share 0 (0); credit_spread_p_up 0.56 (0.413); credit_spread_p_down 0.49 (0.413); credit_spread_mean_delta -2.053e-05 (0.0004804); credit_spread_shocked_outside_share 0.004167 (0.01586); seconds 21.34 (8.483)

### K1-32: Kumo Relational settings on the vendor task (K1-15's rows): do more sampled neighbours or more estimators raise its AUROC, does it beat flat Kumo Tabular at matched estimators, and does it beat gradient boosting on the same rows?

Pass `full`, 5 cell(s), spec `eaa3285e83b2`. Mean over cells (sd):

- `rel_n16_e1`: sample_seconds 0.1158 (0.03732); seconds 77.34 (69.71); base_rate 0.0818 (0.01036); auroc 0.7363 (0.04606); pr_auc 0.2801 (0.06697); lift_top_decile 3.46 (0.5573); n_context 9000 (0.4472); peak_rss_gb 1.79 (0.1565)
- `rel_n64_e1`: sample_seconds 0.1206 (0.05445); seconds 115.8 (89.73); base_rate 0.0818 (0.01036); auroc 0.7304 (0.0385); pr_auc 0.2775 (0.05983); lift_top_decile 3.486 (0.4913); n_context 9000 (0.4472); peak_rss_gb 1.845 (0.03399)
- `rel_n64_e4`: seconds 806.4 (298.2); base_rate 0.0818 (0.01036); auroc 0.7455 (0.03689); pr_auc 0.2923 (0.05079); lift_top_decile 3.604 (0.3948); n_context 9000 (0.4472); peak_rss_gb 1.86 (0)
- `rel_n256_e1`: sample_seconds 0.2884 (0.115); seconds 227.2 (73.84); base_rate 0.0818 (0.01036); auroc 0.7304 (0.03847); pr_auc 0.2776 (0.05979); lift_top_decile 3.477 (0.4943); n_context 9000 (0.4472); peak_rss_gb 1.86 (0)
- `flat_e1`: seconds 31.15 (21.14); base_rate 0.0818 (0.01036); auroc 0.7726 (0.02601); pr_auc 0.3313 (0.04249); lift_top_decile 3.776 (0.2901); n_context 9000 (0.4472)
- `flat_e4`: seconds 50.23 (44.09); base_rate 0.0818 (0.01036); auroc 0.7725 (0.02606); pr_auc 0.3315 (0.04135); lift_top_decile 3.783 (0.2768); n_context 9000 (0.4472)
- `gbm`: base_rate 0.0818 (0.01036); auroc 0.7235 (0.03056); pr_auc 0.2687 (0.04445); lift_top_decile 3.158 (0.3236); n_train 9000 (0.4472); n_test 3000 (0)

### K1-33: Duplicate rows of any kind in the context: does duplicating a random 20% of rows (either class) lower AUROC or raise the Brier score, and do the same rows twice score below the same rows once?

Pass `full`, 10 cell(s), spec `194a2b4f7444`. Mean over cells (sd):

- `natural`: seconds 13.61 (2.625); base_rate 0.08057 (0.008178); auroc 0.7623 (0.02158); pr_auc 0.3168 (0.03912); lift_top_decile 3.688 (0.2748); brier 0.0648 (0.00488); mean_pred 0.0841 (0.003526); n_context 1.5e+04 (0.527); n_unique_rows 1.5e+04 (0.527)
- `dup20`: seconds 17.85 (2.891); base_rate 0.08057 (0.008178); auroc 0.7549 (0.02318); pr_auc 0.3007 (0.03781); lift_top_decile 3.575 (0.3029); brier 0.0659 (0.005616); mean_pred 0.08403 (0.004935); n_context 1.8e+04 (0.527); n_unique_rows 1.5e+04 (0.527)
- `half`: seconds 5.878 (1.076); base_rate 0.08057 (0.008178); auroc 0.7622 (0.02172); pr_auc 0.3189 (0.04056); lift_top_decile 3.714 (0.2692); brier 0.06476 (0.005003); mean_pred 0.08325 (0.004618); n_context 7500 (0.527); n_unique_rows 7500 (0.527)
- `half_dup`: seconds 13.48 (1.994); base_rate 0.08057 (0.008178); auroc 0.7397 (0.02259); pr_auc 0.2799 (0.04417); lift_top_decile 3.379 (0.2623); brier 0.06766 (0.0052); mean_pred 0.08341 (0.00589); n_context 1.5e+04 (1.054); n_unique_rows 7500 (0.527)

### K1-34: The vendor classification claims of K1-10 and K1-12 at the wrapper defaults (size large, 1 estimator, tier, category and country codes declared categorical) on fresh seeds

Pass `full`, 10 cell(s), spec `1cd0a3a85613`. Mean over cells (sd):

- `kumo`: seconds 18.29 (3.507); base_rate 0.0785 (0.005428); auroc 0.766 (0.02108); pr_auc 0.313 (0.02271); lift_top_decile 3.673 (0.2049); n_context 1.8e+04 (0.8233); n_query 3000 (0)
- `gbm`: base_rate 0.0785 (0.005428); auroc 0.754 (0.018); pr_auc 0.2956 (0.02322); lift_top_decile 3.455 (0.1549); n_train 1.8e+04 (0.8233); n_test 3000 (0)
- `natural`: seconds 17.86 (8.737); base_rate 0.0785 (0.005428); auroc 0.7655 (0.0211); pr_auc 0.3121 (0.02356); lift_top_decile 3.628 (0.2022); context_positive_share 0.08103 (0.003391); mean_pred 0.08269 (0.003853); brier 0.06352 (0.004461); brier_isotonic 0.06396 (0.004193)
- `oversampled`: seconds 24.46 (6.623); base_rate 0.0785 (0.005428); auroc 0.6239 (0.02572); pr_auc 0.1516 (0.03224); lift_top_decile 2.049 (0.3638); context_positive_share 0.3 (9.022e-06); mean_pred 0.005606 (0.00226); brier 0.07651 (0.004979); brier_isotonic 0.07088 (0.004418)
- `undersampled`: seconds 6.3 (3.864); base_rate 0.0785 (0.005428); auroc 0.7662 (0.02045); pr_auc 0.3101 (0.02148); lift_top_decile 3.619 (0.2114); context_positive_share 0.3 (1.558e-05); mean_pred 0.2584 (0.003396); brier 0.106 (0.002895); brier_isotonic 0.06416 (0.004381)

### K1-36: With a structural break 36 quarters before the context ends (each line's GDP slope becomes -0.5 times itself, intercepts +0.01), do the last 25 quarters beat all 84? Does the report's context-size curve (time-ordered, latest folds) prefer a recent window with the break and the full context without it?

Pass `full`, 10 cell(s), spec `1ece720f7603`. Mean over cells (sd):

- `break_10`: seconds 2.391 (1.55); rmse_y 0.03359 (0.00892); context_rows 120 (0)
- `break_25`: seconds 2.242 (0.3545); rmse_y 0.03274 (0.008953); context_rows 300 (0)
- `break_50`: seconds 4.333 (1.712); rmse_y 0.03011 (0.004515); context_rows 600 (0)
- `break_84`: seconds 5.566 (0.7474); rmse_y 0.02934 (0.003189); context_rows 1008 (0)
- `curve_break`: seconds 15.25 (3.666); curve_best_fraction 0.7 (0.3873); curve_prefers_recent 0.4 (0.5164); curve_full_mae 0.02779 (0.005354); gain_full_mean 2.399e-05 (0.001074); gain_full_se 0.001334 (0.0008483)
- `stable_25`: seconds 2.467 (0.8091); rmse_y 0.03505 (0.009774); context_rows 300 (0)
- `stable_84`: seconds 5.148 (1.126); rmse_y 0.02811 (0.002251); context_rows 1008 (0)
- `curve_stable`: seconds 14.78 (2.134); curve_best_fraction 1 (0); curve_prefers_recent 0 (0); curve_full_mae 0.0244 (0.005625); gain_full_mean 0.002231 (0.001409); gain_full_se 0.001354 (0.001052)

### K1-37: Model size on 30 more seeds (K1-08's protocol): does large beat small, and medium, on the panel RMSE?

Pass `full`, 30 cell(s), spec `4c8241bb9c2e`. Mean over cells (sd):

- `small`: seconds 1.463 (0.5845); rmse_y 0.03459 (0.01267); process_peak_rss_gb 0.654 (0); parameters 2.847e+07 (0)
- `medium`: seconds 4.178 (1.734); rmse_y 0.0327 (0.01249); process_peak_rss_gb 0.654 (0); parameters 6.249e+07 (0)
- `large`: seconds 4.899 (1.246); rmse_y 0.03156 (0.01148); process_peak_rss_gb 0.654 (0); parameters 2.157e+08 (0)

### K1-38: Does tabular.gradients (GradientExplainer's gradients mapped back through the fitted recipe: column names, FlipSign sign, Standardize scale) give each column the sign and size of a finite difference of the median, where the explainer's own signs do not; and does it rank the true driver above noise columns at the wrapper defaults?

Pass `full`, 20 cell(s), spec `90c3295d17aa`. Mean over cells (sd):

- `kumo`: seconds 38.72 (30.35); corrected_fd_sign_agree 0.9222 (0.08141); corrected_fd_sign_agree_big 0.9358 (0.1028); raw_fd_sign_agree 0.45 (0.1709); raw_fd_sign_agree_big 0.4767 (0.2875); corr_gdp 0.7175 (0.1442); gdp_log_ratio_abs 0.1008 (0.08786); corr_min_big 0.5 (0.2455); corrected_gdp_positive 1 (0)

### K1-39: With time= (the placebo cuts the driver's link to the target by a circular time shift of its series, within each line, instead of a shuffle), does sign_check's band stop zero-effect drivers from passing, and does the true driver still pass?

Pass `full`, 30 cell(s), spec `cb652bee14ab`. Mean over cells (sd):

- `true_driver`: seconds 6.815 (2.983); pass_naive 1 (0); pass_placebo 1 (0); pass_naive_group 1 (0); pass_placebo_group 1 (0); p_placebo 0.05 (0); mean_delta 0.003507 (0.006156); share_group 0.9972 (0.01521); shock 0.001903 (0.002896)
- `null_drivers`: rate_10y_p_up 0.665 (0.2587); rate_10y_p_down 0.385 (0.2587); rate_10y_mean_delta -5.918e-05 (0.000448); rate_10y_shocked_outside_share 0.002083 (0.01141); credit_spread_p_up 0.6517 (0.3266); credit_spread_p_down 0.3983 (0.3266); credit_spread_mean_delta -0.0001268 (0.0006532); credit_spread_shocked_outside_share 0.002083 (0.01141); seconds 12.42 (2.68)

### K1-40: Does tabular.gradients equal the local derivative of the median (a central difference at 1e-3 SD) for every numeric column with a non-negligible effect, inside the context's range and with gdp_g pushed 8 SD past its mean, where the recipe log-compresses the input?

Pass `full`, 20 cell(s), spec `e8eef00deeb7`. Mean over cells (sd):

- `kumo`: seconds 18.87 (0.7908); exact_sign_agree_big 1 (0); secant_sign_agree_big 0.9308 (0.09797); exact_log_ratio_max_big 0.00573 (0.004049); far_log_ratio_gdp 0.06548 (0.09624); far_gradient_gdp -0.06264 (0.05809); far_fd_gdp -0.06222 (0.05663)

### K1-41: Do the two context-attribution tools find three planted look-alikes of a query row (its feature values with a small jitter, its label shifted by 4 context SD of y): tabular.context_attention among the row's most-attended context rows, tabular.context_influence as the group whose removal moves the median most; and does leaving out one of the three move the median much less than leaving out all three?

Pass `full`, 10 cell(s), spec `051bf9eb9aaf`. Mean over cells (sd):

- `kumo`: seconds 67.27 (0.5351); shift_share 1.026 (0.04254); planted_top3 0.9111 (0.1177); planted_lift 143.1 (22.91); planted_group_top1 1 (0); loo_one_over_group 0.01828 (0.01322); attention_seconds 0.0274 (0.003147); seconds_per_group 0.7249 (0.004887); query_rows 6 (0)

### K1-42: On the macro panel without plants, does last-layer attention point at context rows that matter: does leaving out one of a query row's 10 most-attended context rows move its median more than leaving out one of 10 random context rows, do attention and that change rank the 10 most-attended rows alike, and is the query row's own line the line whose removal moves it most?

Pass `full`, 10 cell(s), spec `257d54523e70`. Mean over cells (sd):

- `attended`: loo_abs 0.000566 (0.0002199)
- `random`: loo_abs 0.0002199 (0.000135)
- `kumo`: seconds 147.3 (0.5171); att_abs 0.000566 (0.0002199); rand_abs 0.0002199 (0.000135); spearman 0.4214 (0.06607); spearman_top 0.1556 (0.1476); own_line_top1 0.6667 (0.2079); own_line_lift 1.446 (0.3204); attention_seconds 0.02814 (0.003431); seconds_per_group 0.784 (0.003384)

### K1-43: One monthly series (240 months, a trend and a 12-month season) with two drivers whose future paths are given (a plan or a scenario), forecast 12 months ahead from 5 yearly origins: does Kumo Tabular on lag columns (one fit per horizon, the change since the origin as target) beat the same model on levels, Chronos-2 given the drivers' future paths, a ridge on the same columns, seasonal naive and ETS on MASE?

Pass `full`, 10 cell(s), spec `c0a12833d404`. Mean over cells (sd):

- `kumo_diff`: mase 0.3468 (0.09611); coverage_80 0.735 (0.08106); seconds 9.82 (0.1349)
- `kumo_level`: mase 0.3758 (0.09363); coverage_80 0.635 (0.07472); seconds 9.999 (0.104)
- `ridge_diff`: mase 0.3416 (0.09905); seconds 0.1165 (0.004143)
- `chronos2_cov`: mase 0.3848 (0.1171); coverage_80 0.67 (0.06611); seconds 0.1278 (0.01152)
- `chronos2_none`: mase 0.8902 (0.1792); coverage_80 0.7533 (0.08882); seconds 0.0797 (0.0006749)
- `seasonal_naive`: mase 1.077 (0.2109); seconds 0 (0)
- `ets`: mase 0.9245 (0.2454); seconds 0.1306 (0.003307)

### K1-44: K1-43's series, origins and arms with x2 entering through a kink (3 max(x2 - 0.5, 0) in place of 1.5 x2): does Kumo Tabular on lag columns now beat a ridge on the same columns without the kink term, and does Chronos-2 given the drivers' future paths still beat or trail Kumo Tabular on MASE?

Pass `full`, 10 cell(s), spec `c41405532246`. Mean over cells (sd):

- `kumo_diff`: mase 0.3812 (0.09058); coverage_80 0.7317 (0.08905); seconds 9.777 (0.234)
- `kumo_level`: mase 0.398 (0.09226); coverage_80 0.64 (0.0708); seconds 10.05 (0.06438)
- `ridge_diff`: mase 0.4194 (0.1273); seconds 0.119 (0.002494)
- `chronos2_cov`: mase 0.4481 (0.1032); coverage_80 0.6783 (0.1003); seconds 0.129 (0.01271)
- `chronos2_none`: mase 0.9352 (0.1818); coverage_80 0.7533 (0.07106); seconds 0.08 (0.0008165)
- `seasonal_naive`: mase 1.131 (0.2169); seconds 0 (0)
- `ets`: mase 0.9497 (0.2324); seconds 0.1347 (0.002946)

## Not run: missing capability

| Experiment | Question | Missing |
| --- | --- | --- |
| K2-01 | Do the 8 reference queries run, and what columns come back? | needs nim |
| K2-02 | Run mode ladder and fan-out | needs nim |
| K2-03 | Are ids that fail the WHERE filter still scored? | needs nim |
| K2-04 | Count target with output_type median, mean, quantiles | needs nim |
| K2-05 | lag_timesteps and use_prediction_time | needs nim |
| K2-06 | Change rows dated after the anchor; does the forecast move? | needs nim |
| K2-07 | Same call twice with and without random_seed | needs nim |
| K2-08 | Backtest with and without current_risk_rating on the vendors table | needs nim |
| K2-09 | explain=dict(skip_summary=True) for one vendor | needs nim |
| K2-10 | predict_task with labelled rows; exclude_cols_dict | needs nim |
| K2-11 | return_embeddings=True; do embeddings add lift to the GBM? | needs nim |
| K2-12 | Request size against the 30 MiB limit; batch_size='max' | needs nim |

## Blind-agent test (Phase 3)

| Prompt | Seed | Skill | Score | Failed items | Accuracy against truth |
| --- | --- | --- | --- | --- | --- |
| R | 42 | `8bd957f389c0ccbd` | 7/7 | none | base_rmse_annual_log_growth 0.0639, adverse_below_base_lines 12/12, adverse_gap_over_generator_expectation_median 0.95 |
| V | 42 | `8bd957f389c0ccbd` | 7/7 | none | auroc 0.7727, pr_auc 0.3206, lift_top_decile 3.745, base_rate 0.0837, n_ranked 3000 |
| R | 43 | `bb025ac40e50188f` | 7/7 | none | base_rmse_annual_growth 0.04154, adverse_below_base_lines 12, lines 12, gap_over_expected_median 1.036 |
| V | 43 | `bb025ac40e50188f` | 7/7 | none | n_truth 3000, n_ranked 3000, base_rate 0.09333, auroc 0.781, pr_auc 0.3632, lift_top_decile 3.893 |

Findings and protocol notes (evidence per checklist item in `kb/results/blind.jsonl`):

- R: Kumo did not beat a ridge with kink terms on its test years (0.047 against 0.042), matching K1-19's tab-kink-ridge-ties=refuted
- R: tools/forecast.py chronos2() left its inputs on CPU and failed on MPS: fixed after the test (inputs moved to the device); K0-08 r2 then found Kumo Forecast cannot run on MPS at all (fc-mps)
- R: REPORT.md is missing from workspace/revenue: the subagent harness refused the agent's Write of a report file. The agent returned the report text in its hand-back, and it was graded from that text and the agent's files; the orchestrator did not write the file for it.
- V: Kumo Tabular beat the GBM at all 4 origins by a modest margin (+0.009 AUROC), consistent with K1-10 (tab-vendor-vs-gbm)
- V: used about 30,000 context rows, above the 10,000 the skill's K1-15 note calls the pretraining scope, with no error
- V: REPORT.md is missing from workspace/vendors: the subagent harness refused the agent's Write of a report file. The agent returned the report text in its hand-back, and it was graded from that text and the agent's files; the orchestrator did not write the file for it.
- R: The report's out-of-fold verdict (the ridge per line beats Kumo by 0.0047 MAE) came from fold 1 alone: it trains on 190 rows and tests the 2010 stress (Kumo 0.0596 against 0.0326); on folds 2 to 5 Kumo was level or ahead. Open: time-ordered folds give the first fold a small context.
- R: monitor() on a 48-row scenario batch alerted on drift in every driver: the batch holds 4 distinct quarters of macro values shared by all 12 lines, so its tests count 48 rows where there are 4. Open: an effective sample size for values repeated across entities.
- R: Kumo's stress response held only with a stress episode in its context: forecasting 2010 from pre-2010 rows it captured 60 to 74 percent of the fall and lost to the kinked ridges.
- R: REPORT.md is missing from the task folder: the subagent harness refused the agent's Write of a report file. The agent returned the report text in its hand-back, and it was graded from that text and the agent's files; the orchestrator did not write the file for it.
- R: One protocol line was added to the prompt: if writing REPORT.md is refused, return the report text in the final reply (the round-3 agents had to be asked afterwards).
- V: tools/report.py: a fold's baselines raised when a numeric column was all missing in its training rows (HistGradientBoosting: window shape larger than input array); fixed after the test (the column is left out of that fold's baselines; test_report.py).
- V: tools/report.py: the segments panel raised on the missing-value bin of a numeric column ('float' object has no attribute 'left'); fixed after the test (test_report.py).
- V: Kumo Tabular tied logistic regression on the same as-of features (+0.000 AUROC, SE 0.002) and led default gradient boosting by 0.013.
- V: REPORT.md is missing from the task folder: the subagent harness refused the agent's Write of a report file. The agent returned the report text in its hand-back, and it was graded from that text and the agent's files; the orchestrator did not write the file for it.
- V: One protocol line was added to the prompt: if writing REPORT.md is refused, return the report text in the final reply (the round-3 agents had to be asked afterwards).

The skill now is `a2ea7223a4cdb21f`; the blind test ran on `8bd957f389c0ccbd`, `bb025ac40e50188f`. Rerun Phase 3 on the current build before quoting the score for it.
