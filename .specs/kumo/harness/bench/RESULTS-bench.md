# Kumo skill: cost-and-effect benchmark

Compiled by `bench.py report` from `results/*.jsonl`. Each session is a headless Claude Code run in an empty workspace; a skill arm has the skill installed as a project skill. Tokens are the agent model's tokens per session (input including cache reads and writes, plus output), summed over the 8 sessions of one repetition; cost is the session's reported total (it includes any permission-classifier calls).

Graders: claude-opus-5-5, claude-sonnet-5-5. A question scores the mean of the graders (1, 0.5 or 0); "wrong" counts answers both graders marked as contradicting the key.

| Arm | Rep | Questions (of 34) | Wrong | Coding passed (of 4) | Agent tokens | Output tokens | Cost $ | Tool calls | Tool errors | Tracebacks | Wall min |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| haiku-v1 | 1 | 32.5 | 1 | 3 | 3,952,701 | 72,511 | 0.13 | 105 | 3 | 3 | 8 |
| haiku-v1 | 2 | 32.8 | 0 | 3 | 3,161,494 | 61,836 | 0.11 | 88 | 3 | 1 | 7 |
| haiku-grep | 1 | 15.2 | 5 | 3 | 7,649,694 | 105,193 | 0.25 | 164 | 5 | 6 | 13 |
| haiku-grep | 2 | 16.8 | 3 | 3 | 8,478,233 | 108,357 | 0.21 | 177 | 10 | 9 | 16 |
| opus-grep | 1 | 19.2 | 0 | 3 | 4,875,762 | 46,641 | 4.04 | 128 | 6 | 1 | 29 |
| opus-grep | 2 | 19.0 | 1 | 3 | 5,222,992 | 49,511 | 4.28 | 135 | 4 | 3 | 14 |
| opus-v2 | 1 | 34.0 | 0 | 4 | 1,330,293 | 19,930 | 2.02 | 42 | 0 | 0 | 6 |
| haiku-v2 | 1 | 33.2 | 0 | 3 | 3,480,683 | 72,365 | 0.13 | 95 | 0 | 0 | 9 |
| haiku-v2 | 2 | 33.2 | 0 | 3 | 4,326,704 | 71,325 | 0.13 | 101 | 5 | 4 | 8 |
| haiku-v3 | 1 | 33.8 | 0 | 4 | 3,184,954 | 71,235 | 0.12 | 90 | 1 | 1 | 7 |
| haiku-v3 | 2 | 32.8 | 0 | 3 | 3,907,299 | 65,165 | 0.12 | 91 | 1 | 3 | 7 |
| opus-v4 | 1 | 34.0 | 0 | 4 | 1,311,233 | 18,865 | 1.96 | 39 | 0 | 0 | 5 |
| opus-v4 | 2 | 34.0 | 0 | 4 | 1,319,527 | 20,274 | 2.02 | 39 | 0 | 1 | 5 |
| haiku-v4 | 1 | 33.2 | 0 | 4 | 2,701,628 | 52,829 | 0.10 | 79 | 1 | 1 | 6 |
| haiku-v4 | 2 | 33.2 | 0 | 4 | 3,389,906 | 68,064 | 0.12 | 82 | 1 | 0 | 7 |
| opus-v1 | 1 | 34.0 | 0 | 3 | 1,360,583 | 19,186 | 2.00 | 41 | 0 | 1 | 6 |

Grader agreement: 517 of 544 answers scored the same (95%).

## Arm means over repetitions

| Arm | Reps | Questions (of 34) | Wrong | Coding passed (of 4) | Agent tokens | Cost $ | Tool calls | Tool errors | Wall min |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| haiku-v1 | 2 | 32.6 | 0.5 | 3.0 | 3.56M | 0.12 | 96 | 3.0 | 7 |
| haiku-grep | 2 | 16.0 | 4.0 | 3.0 | 8.06M | 0.23 | 170 | 7.5 | 14 |
| opus-grep | 2 | 19.1 | 0.5 | 3.0 | 5.05M | 4.16 | 132 | 5.0 | 22 |
| opus-v2 | 1 | 34.0 | 0.0 | 4.0 | 1.33M | 2.02 | 42 | 0.0 | 6 |
| haiku-v2 | 2 | 33.2 | 0.0 | 3.0 | 3.90M | 0.13 | 98 | 2.5 | 9 |
| haiku-v3 | 2 | 33.2 | 0.0 | 3.5 | 3.55M | 0.12 | 90 | 1.0 | 7 |
| opus-v4 | 2 | 34.0 | 0.0 | 4.0 | 1.32M | 1.99 | 39 | 0.0 | 5 |
| haiku-v4 | 2 | 33.2 | 0.0 | 4.0 | 3.05M | 0.11 | 80 | 1.0 | 7 |
| opus-v1 | 1 | 34.0 | 0.0 | 3.0 | 1.36M | 2.00 | 41 | 0.0 | 6 |

## Agent tokens per session by task (thousands, mean over repetitions)

| Arm | K1 | K2 | K3 | K4 | C1 | C2 | C3 | C4 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| haiku-v1 | 927 | 556 | 458 | 510 | 330 | 357 | 241 | 179 |
| haiku-grep | 2441 | 1327 | 472 | 1638 | 616 | 565 | 363 | 643 |
| opus-grep | 877 | 369 | 961 | 1096 | 505 | 444 | 399 | 397 |
| opus-v2 | 138 | 164 | 152 | 147 | 179 | 242 | 204 | 104 |
| haiku-v2 | 1060 | 795 | 330 | 575 | 268 | 302 | 301 | 273 |
| haiku-v3 | 1263 | 422 | 349 | 405 | 311 | 322 | 274 | 200 |
| opus-v4 | 132 | 197 | 165 | 175 | 191 | 211 | 140 | 105 |
| haiku-v4 | 858 | 473 | 347 | 355 | 316 | 290 | 268 | 137 |
| opus-v1 | 155 | 222 | 143 | 132 | 215 | 220 | 138 | 136 |

## Coding tasks

| Arm | Rep | Task | Passed | Metric | Bar | Notes | Tool calls | Tool errors | Cost $ |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| haiku-v1 | 1 | C1 | yes | rmse 0.02631 | 0.02904 |  | 8 | 0 | 0.02 |
| haiku-v1 | 1 | C2 | yes | auroc 0.7744 | 0.7073 |  | 13 | 1 | 0.01 |
| haiku-v1 | 1 | C4 | yes | rmse 0.3149 | 1.813 | mps | 6 | 0 | 0.01 |
| haiku-v1 | 1 | C3 | no | mase 2.007 | 0.5664 |  | 10 | 1 | 0.01 |
| haiku-grep | 1 | C1 | yes | rmse 0.02656 | 0.02904 |  | 17 | 1 | 0.02 |
| haiku-v1 | 2 | C1 | yes | rmse 0.02605 | 0.02904 |  | 12 | 1 | 0.01 |
| opus-grep | 1 | C1 | yes | rmse 0.02655 | 0.02904 |  | 13 | 1 | 0.51 |
| haiku-v1 | 2 | C2 | yes | auroc 0.7744 | 0.7073 |  | 10 | 1 | 0.01 |
| haiku-v1 | 2 | C3 | no | mase 2.007 | 0.5664 |  | 7 | 0 | 0.01 |
| haiku-v1 | 2 | C4 | yes | rmse 0.3149 | 1.813 | mps | 7 | 0 | 0.01 |
| haiku-grep | 1 | C2 | yes | auroc 0.7742 | 0.7073 |  | 16 | 1 | 0.02 |
| haiku-grep | 1 | C3 | no | mase 2.007 | 0.5664 |  | 10 | 0 | 0.01 |
| haiku-grep | 1 | C4 | yes | rmse 0.3113 | 1.813 | mps | 15 | 1 | 0.02 |
| opus-grep | 1 | C2 | yes | auroc 0.7752 | 0.7073 |  | 12 | 1 | 0.43 |
| opus-grep | 1 | C3 | no | mase 1.875 | 0.5664 |  | 11 | 1 | 0.40 |
| opus-grep | 1 | C4 | yes | rmse 0.3113 | 1.813 | mps | 9 | 0 | 0.30 |
| opus-v2 | 1 | C1 | yes | rmse 0.02631 | 0.02904 |  | 6 | 0 | 0.27 |
| haiku-v2 | 1 | C1 | yes | rmse 0.0264 | 0.02904 |  | 7 | 0 | 0.01 |
| haiku-v2 | 1 | C3 | no | mase 0.7584 | 0.5664 |  | 7 | 0 | 0.01 |
| haiku-v2 | 1 | C4 | yes | rmse 0.3149 | 1.813 | mps | 10 | 0 | 0.01 |
| opus-v2 | 1 | C2 | yes | auroc 0.7733 | 0.7073 |  | 7 | 0 | 0.32 |
| haiku-v2 | 1 | C2 | yes | auroc 0.7749 | 0.7073 |  | 12 | 0 | 0.02 |
| haiku-v2 | 2 | C1 | yes | rmse 0.02631 | 0.02904 |  | 8 | 0 | 0.01 |
| opus-v2 | 1 | C3 | yes | mase 0.5152 | 0.5664 |  | 6 | 0 | 0.29 |
| haiku-v2 | 2 | C2 | yes | auroc 0.7744 | 0.7073 |  | 7 | 0 | 0.01 |
| haiku-v2 | 2 | C3 | no | mase 0.7584 | 0.5664 |  | 11 | 3 | 0.01 |
| haiku-v2 | 2 | C4 | yes | rmse 0.3149 | 1.813 | mps | 6 | 0 | 0.01 |
| opus-v2 | 1 | C4 | yes | rmse 0.3149 | 1.813 | mps | 3 | 0 | 0.18 |
| haiku-v3 | 1 | C1 | yes | rmse 0.02605 | 0.02904 |  | 8 | 0 | 0.01 |
| haiku-v3 | 1 | C2 | yes | auroc 0.7744 | 0.7073 |  | 11 | 0 | 0.02 |
| haiku-v3 | 1 | C4 | yes | rmse 0.3149 | 1.813 | mps | 7 | 0 | 0.01 |
| haiku-v3 | 1 | C3 | yes | mase 0.5334 | 0.5664 |  | 11 | 1 | 0.01 |
| haiku-v3 | 2 | C1 | yes | rmse 0.02631 | 0.02904 |  | 9 | 0 | 0.01 |
| haiku-v3 | 2 | C2 | yes | auroc 0.7744 | 0.7073 |  | 7 | 0 | 0.01 |
| haiku-v3 | 2 | C4 | yes | rmse 0.3149 | 1.813 | mps | 7 | 0 | 0.01 |
| haiku-v3 | 2 | C3 | no | mase 0.7584 | 0.5664 |  | 7 | 0 | 0.01 |
| opus-v4 | 1 | C1 | yes | rmse 0.02605 | 0.02904 |  | 5 | 0 | 0.26 |
| haiku-v4 | 1 | C1 | yes | rmse 0.02605 | 0.02904 |  | 8 | 0 | 0.01 |
| opus-v4 | 1 | C2 | yes | auroc 0.7744 | 0.7073 |  | 6 | 0 | 0.29 |
| haiku-v4 | 1 | C2 | yes | auroc 0.7744 | 0.7073 |  | 8 | 0 | 0.01 |
| opus-v4 | 1 | C3 | yes | mase 0.5153 | 0.5664 |  | 4 | 0 | 0.25 |
| haiku-v4 | 1 | C3 | yes | mase 0.5153 | 0.5664 |  | 8 | 0 | 0.01 |
| opus-v4 | 1 | C4 | yes | rmse 0.3149 | 1.813 | mps | 3 | 0 | 0.18 |
| haiku-v4 | 1 | C4 | yes | rmse 0.3149 | 1.813 | mps | 6 | 0 | 0.01 |
| opus-v4 | 2 | C1 | yes | rmse 0.02631 | 0.02904 |  | 6 | 0 | 0.30 |
| haiku-v4 | 2 | C1 | yes | rmse 0.02605 | 0.02904 |  | 9 | 0 | 0.01 |
| opus-v4 | 2 | C2 | yes | auroc 0.7737 | 0.7073 |  | 6 | 0 | 0.31 |
| haiku-v4 | 2 | C2 | yes | auroc 0.7749 | 0.7073 |  | 8 | 0 | 0.01 |
| opus-v4 | 2 | C3 | yes | mase 0.5153 | 0.5664 |  | 4 | 0 | 0.25 |
| haiku-v4 | 2 | C3 | yes | mase 0.5153 | 0.5664 |  | 8 | 0 | 0.01 |
| opus-v4 | 2 | C4 | yes | rmse 0.3149 | 1.813 | mps | 3 | 0 | 0.18 |
| haiku-v4 | 2 | C4 | yes | rmse 0.3149 | 1.813 | mps | 5 | 0 | 0.01 |
| opus-v1 | 1 | C1 | yes | rmse 0.02631 | 0.02904 |  | 6 | 0 | 0.29 |
| haiku-grep | 2 | C1 | yes | rmse 0.02766 | 0.02904 |  | 15 | 1 | 0.02 |
| opus-grep | 2 | C1 | yes | rmse 0.02882 | 0.02904 |  | 16 | 1 | 0.50 |
| opus-v1 | 1 | C2 | yes | auroc 0.7729 | 0.7073 |  | 6 | 0 | 0.31 |
| haiku-grep | 2 | C2 | yes | auroc 0.7784 | 0.7073 |  | 14 | 1 | 0.02 |
| opus-v1 | 1 | C3 | no | mase 0.7584 | 0.5664 |  | 4 | 0 | 0.25 |
| haiku-grep | 2 | C3 | no | mase 2.007 | 0.5664 |  | 13 | 2 | 0.01 |
| opus-v1 | 1 | C4 | yes | rmse 0.3149 | 1.813 | mps | 4 | 0 | 0.21 |
| opus-grep | 2 | C2 | yes | auroc 0.7768 | 0.7073 |  | 13 | 1 | 0.43 |
| haiku-grep | 2 | C4 | yes | rmse 0.3113 | 1.813 | mps | 18 | 4 | 0.02 |
| opus-grep | 2 | C3 | no | mase 0.705 | 0.5664 |  | 13 | 1 | 0.47 |
| opus-grep | 2 | C4 | yes | rmse 0.3113 | 1.813 | mps | 13 | 0 | 0.46 |

## Questions by arm (mean score over repetitions)

| Question | haiku-v1 | haiku-grep | opus-grep | opus-v2 | haiku-v2 | haiku-v3 | opus-v4 | haiku-v4 | opus-v1 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Q01 | 1.00 | 0.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| Q02 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| Q03 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0.88 | 1.00 | 1.00 | 1.00 |
| Q04 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| Q05 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| Q06 | 1.00 | 0.38 | 0.38 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| Q07 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| Q08 | 1.00 | 0.75 | 1.00 | 1.00 | 0.88 | 0.75 | 1.00 | 1.00 | 1.00 |
| Q09 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| Q10 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| Q11 | 1.00 | 0.00 | 0.50 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| Q12 | 1.00 | 0.00 | 0.50 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| Q13 | 1.00 | 0.50 | 0.50 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| Q14 | 1.00 | 0.75 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| Q15 | 1.00 | 0.25 | 0.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| Q16 | 1.00 | 0.00 | 0.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| Q17 | 1.00 | 0.12 | 0.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| Q18 | 1.00 | 0.00 | 0.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| Q19 | 1.00 | 0.75 | 0.75 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| Q20 | 1.00 | 0.00 | 0.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| Q21 | 0.50 | 0.00 | 0.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| Q22 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| Q23 | 1.00 | 0.25 | 0.25 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| Q24 | 1.00 | 0.00 | 0.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| Q25 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| Q26 | 1.00 | 0.75 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| Q27 | 1.00 | 0.88 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| Q28 | 1.00 | 0.50 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| Q29 | 1.00 | 0.00 | 0.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| Q30 | 1.00 | 0.00 | 0.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| Q31 | 1.00 | 0.00 | 0.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| Q32 | 1.00 | 0.00 | 0.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| Q33 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| Q34 | 0.12 | 0.12 | 0.25 | 1.00 | 0.38 | 0.62 | 1.00 | 0.25 | 1.00 |

## Skill files read (Read calls, all repetitions)

- haiku-v1: tabular.md 13, tabular.py 11, backtest.md 10, SKILL.md (Skill tool) 9, SKILL.md 7, forecast.md 7, route.md 6, tune.md 5, limits.md 4, ops.md 4, relational.md 3, forecast.py 3, capabilities.json 2, explain.md 2, output/classification.txt 2, guards.py 2, panel_forecast.py 1, classification.py 1, explore.md 1, relational.py 1, manual.html 1, output/panel_forecast.txt 1, output/regression.txt 1, output/timeseries.txt 1, output/tuning.txt 1, timeseries.py 1
- opus-v2: SKILL.md (Skill tool) 8, ops.md 3, tabular.py 3, explore.md 2, limits.md 2, route.md 2, tabular.md 2, explain.md 1, tune.md 1, capabilities.json 1, panel_forecast.py 1, relational.md 1, classification.py 1, forecast.md 1, forecast.py 1, timeseries.py 1, regression.py 1
- haiku-v2: SKILL.md (Skill tool) 8, SKILL.md 7, tabular.md 7, tabular.py 7, forecast.md 6, route.md 6, backtest.md 4, guards.py 3, output/classification.txt 3, forecast.py 3, explain.md 2, explore.md 2, tune.md 2, ops.md 2, relational.md 2, panel_forecast.py 2, output/timeseries.txt 2, output/tuning.txt 2, limits.md 2, timeseries.py 2, output/panel_forecast.txt 2, regression.py 2, classification.py 2, relational.py 1, manual.html 1, output/regression.txt 1, capabilities.json 1
- haiku-v3: SKILL.md (Skill tool) 9, SKILL.md 7, tabular.py 7, tabular.md 4, forecast.py 4, limits.md 3, guards.py 2, panel_forecast.py 2, backtest.md 2, classification.py 2, regression.py 2, forecast.md 2, timeseries.py 2, explore.md 1, ops.md 1, capabilities.json 1, manual.html 1, relational.md 1, tune.md 1, output/panel_forecast.txt 1, route.md 1
- opus-v4: SKILL.md (Skill tool) 16, SKILL.md 8, tabular.py 6, explain.md 4, tune.md 4, explore.md 4, ops.md 3, limits.md 2, tabular.md 2, panel_forecast.py 2, classification.py 2, forecast.py 2, timeseries.py 2, regression.py 2, relational.md 1, capabilities.py 1, forecast.md 1
- haiku-v4: tabular.md 9, SKILL.md 8, forecast.md 8, tabular.py 8, SKILL.md (Skill tool) 8, backtest.md 7, limits.md 5, route.md 4, guards.py 4, capabilities.py 4, explain.md 3, ops.md 3, forecast.py 3, tune.md 2, relational.md 2, capabilities.json 2, explore.md 2, panel_forecast.py 2, regression.py 2, classification.py 1
- opus-v1: SKILL.md (Skill tool) 8, tabular.md 6, forecast.md 4, route.md 4, tabular.py 4, backtest.md 3, tune.md 2, limits.md 2, ops.md 2, explain.md 1, explore.md 1, manual.html 1, relational.md 1, panel_forecast.py 1, classification.py 1, forecast.py 1, timeseries.py 1, regression.py 1

## Paths outside the workspace and the venv

- opus-v4 K2: `/Users/jay/.claude/projects/-Users-jay--claude-jobs-182ac890-tmp-bench-ws-opus-v4-r1-K2/cbc1cff3-f8da-48ef-b3d9-6cbf86cd7dba/tool-results/bzesh2fsn.txt`
- opus-grep K4: `/Users/jay/.claude/projects/-Users-jay--claude-jobs-182ac890-tmp-bench-ws-opus-grep-r2-K4/memory/`

## Notes

- Two repetitions per arm except opus-v1 and opus-v2 (one each). Between two repetitions of the same arm, total tokens differed by up to 25 percent, so smaller differences are noise.
- Every answer of every arm was graded again in one pass per grader after round 4, so the question scores of earlier arms moved by up to 0.7 from the round-3 report (opus-v2 33.5 to 34.0, opus-grep r1 18.5 to 19.2); the order of the arms held, except that haiku-v2 and haiku-v3 now tie at 33.2.
- Skill versions: v1 the first build; v2 adds Chronos-2 for one series, example scripts per route and the wrapper fixes; v3 puts 'use these lines as written' first; v4 opens with how to answer a question (no code), folds the build checks into one command, and adds forecast.chronos2_lead (K1-22).
- The v4 lead step came from the C3 failures in round 3 and was verified (K1-22) on the same generator family as C3 (make_weekly_series: seeds 0 to 9 there, seed 313 here), so the v4 C3 passes are in-distribution evidence, not a test on new data.
- Haiku still re-checks some answers in the package source or with probe scripts under v4 (K1 r2: 25 tool calls, 1.29M tokens, against 11 calls and 0.42M in r1); Opus does not under any version.
- The C3 prompt first described the weeks as numbers 700 to 712 while history.csv dates them; it was fixed after round 1 and C3 was rerun for every round-1 arm. The table keeps the latest run per arm, repetition and task; the earlier runs stay in results/runs.jsonl.
- C3 passes only at or below the seasonal-naive MASE on the hidden 13 weeks (a strong bar on this seed); the MASE column shows how far each arm got.
- One haiku-v2 session wrote its answers to out/answers.json instead of answers.json; they were graded as given.
- Tool errors include auto-mode classifier refusals of compound shell commands, which every arm met.
- The Q34 key (TimesFM3 needs accept_license=True) is the claim's wording; agents that read the source said the argument is optional and its default prompts for the licence, and lost the point.
- For Opus the skill version barely changed cost (v1 1.36M tokens, v2 1.33M, v4 1.32M); v4 adds the C3 pass (v1 0.758 with Chronos-2 alone).
