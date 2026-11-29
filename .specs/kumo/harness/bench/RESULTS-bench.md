# Kumo skill: cost-and-effect benchmark

Compiled by `bench.py report` from `results/*.jsonl`. Each session is a headless Claude Code run in an empty workspace; a skill arm has the skill installed as a project skill. Tokens are the agent model's tokens per session (input including cache reads and writes, plus output), summed over the 8 sessions of one repetition; cost is the session's reported total (it includes any permission-classifier calls).

Graders: claude-opus-5-5, claude-sonnet-5-5. A question scores the mean of the graders (1, 0.5 or 0); "wrong" counts answers both graders marked as contradicting the key.

| Arm | Rep | Questions (of 34) | Wrong | Coding passed (of 4) | Agent tokens | Output tokens | Cost $ | Tool calls | Tool errors | Tracebacks | Wall min |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| haiku-v1 | 1 | 32.2 | 1 | 3 | 3,840,421 | 70,711 | 0.13 | 102 | 3 | 3 | 8 |
| haiku-v1 | 2 | 32.0 | 0 | 3 | 3,197,911 | 62,225 | 0.11 | 90 | 3 | 1 | 7 |
| haiku-grep | 1 | 14.5 | 5 | 3 | 7,816,409 | 107,005 | 0.25 | 170 | 6 | 6 | 13 |
| opus-grep | 1 | 19.0 | 0 | 3 | 5,144,708 | 50,263 | 4.26 | 135 | 6 | 1 | 30 |

Grader agreement: 127 of 136 answers scored the same (93%).

## Coding tasks

| Arm | Rep | Task | Passed | Metric | Bar | Notes | Tool calls | Tool errors | Cost $ |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| haiku-v1 | 1 | C1 | yes | rmse 0.02631 | 0.02904 |  | 8 | 0 | 0.02 |
| haiku-v1 | 1 | C2 | yes | auroc 0.7744 | 0.7073 |  | 13 | 1 | 0.01 |
| haiku-v1 | 1 | C4 | yes | rmse 0.3149 | 1.813 | mps | 6 | 0 | 0.01 |
| haiku-v1 | 1 | C3 | no | mase 2.007 | 0.5664 |  | 7 | 1 | 0.01 |
| haiku-grep | 1 | C1 | yes | rmse 0.02656 | 0.02904 |  | 17 | 1 | 0.02 |
| haiku-v1 | 2 | C1 | yes | rmse 0.02605 | 0.02904 |  | 12 | 1 | 0.01 |
| opus-grep | 1 | C1 | yes | rmse 0.02655 | 0.02904 |  | 13 | 1 | 0.51 |
| haiku-v1 | 2 | C2 | yes | auroc 0.7744 | 0.7073 |  | 10 | 1 | 0.01 |
| haiku-v1 | 2 | C3 | no | mase 2.007 | 0.5664 |  | 9 | 0 | 0.01 |
| haiku-v1 | 2 | C4 | yes | rmse 0.3149 | 1.813 | mps | 7 | 0 | 0.01 |
| haiku-grep | 1 | C2 | yes | auroc 0.7742 | 0.7073 |  | 16 | 1 | 0.02 |
| haiku-grep | 1 | C3 | no | mase 2.007 | 0.5664 |  | 16 | 1 | 0.02 |
| haiku-grep | 1 | C4 | yes | rmse 0.3113 | 1.813 | mps | 15 | 1 | 0.02 |
| opus-grep | 1 | C2 | yes | auroc 0.7752 | 0.7073 |  | 12 | 1 | 0.43 |
| opus-grep | 1 | C3 | no | mase 0.6328 | 0.5664 |  | 18 | 1 | 0.62 |
| opus-grep | 1 | C4 | yes | rmse 0.3113 | 1.813 | mps | 9 | 0 | 0.30 |

## Questions by arm (mean score over repetitions)

| Question | haiku-v1 | haiku-grep | opus-grep |
| --- | --- | --- | --- |
| Q01 | 1.00 | 0.00 | 1.00 |
| Q02 | 1.00 | 1.00 | 1.00 |
| Q03 | 1.00 | 1.00 | 1.00 |
| Q04 | 1.00 | 1.00 | 1.00 |
| Q05 | 1.00 | 1.00 | 1.00 |
| Q06 | 1.00 | 0.50 | 0.50 |
| Q07 | 1.00 | 1.00 | 1.00 |
| Q08 | 1.00 | 0.50 | 1.00 |
| Q09 | 1.00 | 1.00 | 1.00 |
| Q10 | 1.00 | 1.00 | 1.00 |
| Q11 | 1.00 | 0.00 | 0.50 |
| Q12 | 1.00 | 0.00 | 0.50 |
| Q13 | 1.00 | 0.50 | 0.50 |
| Q14 | 1.00 | 1.00 | 1.00 |
| Q15 | 1.00 | 0.00 | 0.00 |
| Q16 | 1.00 | 0.00 | 0.00 |
| Q17 | 1.00 | 0.00 | 0.00 |
| Q18 | 1.00 | 0.00 | 0.00 |
| Q19 | 1.00 | 0.75 | 0.75 |
| Q20 | 1.00 | 0.00 | 0.00 |
| Q21 | 0.25 | 0.00 | 0.00 |
| Q22 | 1.00 | 0.75 | 1.00 |
| Q23 | 0.88 | 0.00 | 0.00 |
| Q24 | 0.88 | 0.00 | 0.00 |
| Q25 | 1.00 | 1.00 | 1.00 |
| Q26 | 1.00 | 1.00 | 1.00 |
| Q27 | 1.00 | 0.50 | 1.00 |
| Q28 | 1.00 | 0.00 | 1.00 |
| Q29 | 1.00 | 0.00 | 0.00 |
| Q30 | 1.00 | 0.00 | 0.00 |
| Q31 | 1.00 | 0.00 | 0.00 |
| Q32 | 1.00 | 0.00 | 0.00 |
| Q33 | 1.00 | 1.00 | 1.00 |
| Q34 | 0.12 | 0.00 | 0.25 |

## Skill files read (Read calls, all repetitions)

- haiku-v1: tabular.md 13, tabular.py 11, backtest.md 10, SKILL.md (Skill tool) 9, SKILL.md 7, forecast.md 7, route.md 6, tune.md 5, limits.md 4, ops.md 4, relational.md 3, forecast.py 3, guards.py 3, capabilities.json 2, explain.md 2, output/classification.txt 2, panel_forecast.py 1, classification.py 1, explore.md 1, relational.py 1, manual.html 1, output/panel_forecast.txt 1, output/regression.txt 1, output/timeseries.txt 1, output/tuning.txt 1, timeseries.py 1

## Paths outside the workspace and the venv

None.
