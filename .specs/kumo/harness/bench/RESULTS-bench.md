# Kumo skill: cost-and-effect benchmark

Compiled by `bench.py report` from `results/*.jsonl`. Each session is a headless Claude Code run in an empty workspace; a skill arm has the skill installed as a project skill. Tokens are the agent model's tokens per session (input including cache reads and writes, plus output), summed over the 8 sessions of one repetition; cost is the session's reported total (it includes any permission-classifier calls).

Graders: claude-opus-5-5, claude-sonnet-5-5. A question scores the mean of the graders (1, 0.5 or 0); "wrong" counts answers both graders marked as contradicting the key.

| Arm | Rep | Questions (of 34) | Wrong | Coding passed (of 4) | Agent tokens | Output tokens | Cost $ | Tool calls | Tool errors | Tracebacks | Wall min |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| haiku-v1 | 1 | 32.5 | 1 | 3 | 3,952,701 | 72,511 | 0.13 | 105 | 3 | 3 | 8 |
| haiku-v1 | 2 | 32.2 | 1 | 3 | 3,161,494 | 61,836 | 0.11 | 88 | 3 | 1 | 7 |
| haiku-grep | 1 | 14.5 | 5 | 3 | 7,649,694 | 105,193 | 0.25 | 164 | 5 | 6 | 13 |
| opus-grep | 1 | 18.5 | 1 | 3 | 4,875,762 | 46,641 | 4.04 | 128 | 6 | 1 | 29 |
| opus-v2 | 1 | 33.5 | 0 | 4 | 1,330,293 | 19,930 | 2.02 | 42 | 0 | 0 | 6 |
| haiku-v2 | 1 | 33.0 | 1 | 3 | 3,480,683 | 72,365 | 0.13 | 95 | 0 | 0 | 9 |
| haiku-v2 | 2 | 33.0 | 0 | 3 | 4,326,704 | 71,325 | 0.13 | 101 | 5 | 4 | 8 |
| haiku-v3 | 1 | 34.0 | 0 | 4 | 3,184,954 | 71,235 | 0.12 | 90 | 1 | 1 | 7 |
| haiku-v3 | 2 | 32.5 | 1 | 3 | 3,907,299 | 65,165 | 0.12 | 91 | 1 | 3 | 7 |

Grader agreement: 299 of 306 answers scored the same (98%).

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

## Questions by arm (mean score over repetitions)

| Question | haiku-v1 | haiku-grep | opus-grep | opus-v2 | haiku-v2 | haiku-v3 |
| --- | --- | --- | --- | --- | --- | --- |
| Q01 | 1.00 | 0.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| Q02 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| Q03 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| Q04 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| Q05 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| Q06 | 1.00 | 0.50 | 0.50 | 1.00 | 1.00 | 1.00 |
| Q07 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| Q08 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0.75 |
| Q09 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| Q10 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| Q11 | 1.00 | 0.00 | 0.50 | 1.00 | 1.00 | 1.00 |
| Q12 | 1.00 | 0.00 | 0.50 | 1.00 | 1.00 | 1.00 |
| Q13 | 1.00 | 0.50 | 0.50 | 1.00 | 1.00 | 1.00 |
| Q14 | 1.00 | 0.50 | 1.00 | 1.00 | 1.00 | 1.00 |
| Q15 | 1.00 | 0.00 | 0.00 | 1.00 | 1.00 | 1.00 |
| Q16 | 1.00 | 0.00 | 0.00 | 1.00 | 1.00 | 1.00 |
| Q17 | 1.00 | 0.00 | 0.00 | 1.00 | 1.00 | 1.00 |
| Q18 | 1.00 | 0.00 | 0.00 | 1.00 | 1.00 | 1.00 |
| Q19 | 1.00 | 0.75 | 0.75 | 1.00 | 1.00 | 1.00 |
| Q20 | 1.00 | 0.00 | 0.00 | 1.00 | 1.00 | 1.00 |
| Q21 | 0.50 | 0.00 | 0.00 | 1.00 | 1.00 | 1.00 |
| Q22 | 1.00 | 0.75 | 0.75 | 1.00 | 0.88 | 1.00 |
| Q23 | 0.88 | 0.00 | 0.00 | 1.00 | 1.00 | 1.00 |
| Q24 | 1.00 | 0.00 | 0.00 | 1.00 | 1.00 | 1.00 |
| Q25 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| Q26 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| Q27 | 1.00 | 0.50 | 1.00 | 0.50 | 1.00 | 1.00 |
| Q28 | 1.00 | 0.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| Q29 | 1.00 | 0.00 | 0.00 | 1.00 | 1.00 | 1.00 |
| Q30 | 1.00 | 0.00 | 0.00 | 1.00 | 1.00 | 1.00 |
| Q31 | 1.00 | 0.00 | 0.00 | 1.00 | 1.00 | 1.00 |
| Q32 | 1.00 | 0.00 | 0.00 | 1.00 | 1.00 | 1.00 |
| Q33 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| Q34 | 0.00 | 0.00 | 0.00 | 1.00 | 0.12 | 0.50 |

## Skill files read (Read calls, all repetitions)

- haiku-v1: tabular.md 13, tabular.py 11, backtest.md 10, SKILL.md (Skill tool) 9, SKILL.md 7, forecast.md 7, route.md 6, tune.md 5, limits.md 4, ops.md 4, relational.md 3, forecast.py 3, capabilities.json 2, explain.md 2, output/classification.txt 2, guards.py 2, panel_forecast.py 1, classification.py 1, explore.md 1, relational.py 1, manual.html 1, output/panel_forecast.txt 1, output/regression.txt 1, output/timeseries.txt 1, output/tuning.txt 1, timeseries.py 1
- opus-v2: SKILL.md (Skill tool) 8, ops.md 3, tabular.py 3, explore.md 2, limits.md 2, route.md 2, tabular.md 2, explain.md 1, tune.md 1, capabilities.json 1, panel_forecast.py 1, relational.md 1, classification.py 1, forecast.md 1, forecast.py 1, timeseries.py 1, regression.py 1
- haiku-v2: SKILL.md (Skill tool) 8, SKILL.md 7, tabular.md 7, tabular.py 7, forecast.md 6, route.md 6, backtest.md 4, guards.py 3, output/classification.txt 3, forecast.py 3, explain.md 2, explore.md 2, tune.md 2, ops.md 2, relational.md 2, panel_forecast.py 2, output/timeseries.txt 2, output/tuning.txt 2, limits.md 2, timeseries.py 2, output/panel_forecast.txt 2, regression.py 2, classification.py 2, relational.py 1, manual.html 1, output/regression.txt 1, capabilities.json 1
- haiku-v3: SKILL.md (Skill tool) 9, SKILL.md 7, tabular.py 7, tabular.md 4, forecast.py 4, limits.md 3, guards.py 2, panel_forecast.py 2, backtest.md 2, classification.py 2, regression.py 2, forecast.md 2, timeseries.py 2, explore.md 1, ops.md 1, capabilities.json 1, manual.html 1, relational.md 1, tune.md 1, output/panel_forecast.txt 1, route.md 1

## Paths outside the workspace and the venv

None.

## Notes

- One repetition each for opus-grep, haiku-grep and opus-v2; two for the Haiku skill arms. Between two repetitions of the same arm, total tokens differed by up to 25 percent, so smaller differences are noise.
- The C3 prompt first described the weeks as numbers 700 to 712 while history.csv dates them; it was fixed after round 1 and C3 was rerun for every round-1 arm. The table keeps the latest run per arm, repetition and task; the earlier runs stay in results/runs.jsonl.
- C3 passes only at or below the seasonal-naive MASE on the hidden 13 weeks (a strong bar on this seed); the MASE column shows how far each arm got.
- One haiku-v2 session wrote its answers to out/answers.json instead of answers.json; they were graded as given.
- Tool errors include auto-mode classifier refusals of compound shell commands, which every arm met.
- The Q34 key (TimesFM3 needs accept_license=True) is the claim's wording; agents that read the source said the argument is optional and its default prompts for the licence, and lost the point.
- No opus-v1 arm was run, so the Opus gain is skill against no skill, not v1 against v2.
