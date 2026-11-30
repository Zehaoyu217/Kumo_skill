# Kumo skill: cost-and-effect benchmark

Compiled by `bench.py report` from `results/*.jsonl`. Each session is a headless Claude Code run in an empty workspace; a skill arm has the skill installed as a project skill. Tokens are the agent model's tokens per session (input including cache reads and writes, plus output), summed over the 8 sessions of one repetition; cost is the session's reported total (it includes any permission-classifier calls).

Graders: claude-opus-5-5, claude-sonnet-5-5. A question scores the mean of the graders (1, 0.5 or 0); "wrong" counts answers both graders marked as contradicting the key.

| Arm | Rep | Questions (of 34) | Wrong | Coding passed (of 4) | Round-5 questions (of 16) | Wrong r5 | C5 | Round-6 questions (of 14) | Wrong r6 | C6 | Agent tokens | Output tokens | Cost $ | Tool calls | Tool errors | Tracebacks | Wall min |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| haiku-v1 | 1 | 32.5 | 1 | 3 | - | - | - | - | - | - | 3,952,701 | 72,511 | 0.13 | 105 | 3 | 3 | 8 |
| haiku-v1 | 2 | 32.8 | 0 | 3 | - | - | - | - | - | - | 3,161,494 | 61,836 | 0.11 | 88 | 3 | 1 | 7 |
| haiku-grep | 1 | 15.2 | 5 | 3 | - | - | - | - | - | - | 7,649,694 | 105,193 | 0.25 | 164 | 5 | 6 | 13 |
| haiku-grep | 2 | 16.8 | 3 | 3 | - | - | - | - | - | - | 8,478,233 | 108,357 | 0.21 | 177 | 10 | 9 | 16 |
| opus-grep | 1 | 19.2 | 0 | 3 | - | - | - | - | - | - | 4,875,762 | 46,641 | 4.04 | 128 | 6 | 1 | 29 |
| opus-grep | 2 | 19.0 | 1 | 3 | - | - | - | - | - | - | 5,222,992 | 49,511 | 4.28 | 135 | 4 | 3 | 14 |
| opus-v2 | 1 | 34.0 | 0 | 4 | - | - | - | - | - | - | 1,330,293 | 19,930 | 2.02 | 42 | 0 | 0 | 6 |
| haiku-v2 | 1 | 33.2 | 0 | 3 | - | - | - | - | - | - | 3,480,683 | 72,365 | 0.13 | 95 | 0 | 0 | 9 |
| haiku-v2 | 2 | 33.2 | 0 | 3 | - | - | - | - | - | - | 4,326,704 | 71,325 | 0.13 | 101 | 5 | 4 | 8 |
| haiku-v3 | 1 | 33.8 | 0 | 4 | - | - | - | - | - | - | 3,184,954 | 71,235 | 0.12 | 90 | 1 | 1 | 7 |
| haiku-v3 | 2 | 32.8 | 0 | 3 | - | - | - | - | - | - | 3,907,299 | 65,165 | 0.12 | 91 | 1 | 3 | 7 |
| opus-v4 | 1 | 34.0 | 0 | 4 | - | - | - | - | - | - | 1,311,233 | 18,865 | 1.96 | 39 | 0 | 0 | 5 |
| opus-v4 | 2 | 34.0 | 0 | 4 | - | - | - | - | - | - | 1,319,527 | 20,274 | 2.02 | 39 | 0 | 1 | 5 |
| haiku-v4 | 1 | 33.2 | 0 | 4 | - | - | - | - | - | - | 2,701,628 | 52,829 | 0.10 | 79 | 1 | 1 | 6 |
| haiku-v4 | 2 | 33.2 | 0 | 4 | - | - | - | - | - | - | 3,389,906 | 68,064 | 0.12 | 82 | 1 | 0 | 7 |
| opus-v1 | 1 | 34.0 | 0 | 3 | - | - | - | - | - | - | 1,360,583 | 19,186 | 2.00 | 41 | 0 | 1 | 6 |
| opus-v5 | 1 | 34.0 | 0 | 3 | 15.2 | 1 | yes | 2.2 | 4 | yes | 2,620,869 | 37,766 | 3.70 | 74 | 0 | 1 | 9 |
| haiku-v5 | 1 | 33.0 | 1 | 4 | 15.2 | 0 | yes | 2.0 | 5 | yes | 4,867,387 | 103,641 | 0.19 | 133 | 2 | 1 | 11 |
| opus-v4-r5 | 1 | - | - | - | 3.5 | 5 | yes | - | - | - | 958,761 | 19,646 | 1.33 | 22 | 0 | 0 | 4 |
| haiku-v4-r5 | 1 | - | - | - | 6.0 | 6 | yes | - | - | - | 1,574,559 | 36,958 | 0.06 | 27 | 0 | 0 | 3 |
| opus-v6 | 1 | 33.0 | 0 | 4 | 15.2 | 0 | yes | 13.5 | 0 | yes | 2,317,057 | 33,650 | 3.53 | 65 | 0 | 1 | 12 |
| haiku-v6 | 1 | 32.8 | 0 | 4 | 14.8 | 0 | yes | 12.5 | 1 | yes | 4,402,658 | 89,725 | 0.18 | 113 | 2 | 2 | 13 |

Grader agreement: 781 of 832 answers scored the same (94%).

## Arm means over repetitions

| Arm | Reps | Questions (of 34) | Wrong | Coding passed (of 4) | Round-5 questions (of 16) | Wrong r5 | C5 passed | Round-6 questions (of 14) | Wrong r6 | C6 passed | Agent tokens | Cost $ | Tool calls | Tool errors | Wall min |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| haiku-v1 | 2 | 32.6 | 0.5 | 3.0 | - | - | - | - | - | - | 3.56M | 0.12 | 96 | 3.0 | 7 |
| haiku-grep | 2 | 16.0 | 4.0 | 3.0 | - | - | - | - | - | - | 8.06M | 0.23 | 170 | 7.5 | 14 |
| opus-grep | 2 | 19.1 | 0.5 | 3.0 | - | - | - | - | - | - | 5.05M | 4.16 | 132 | 5.0 | 22 |
| opus-v2 | 1 | 34.0 | 0.0 | 4.0 | - | - | - | - | - | - | 1.33M | 2.02 | 42 | 0.0 | 6 |
| haiku-v2 | 2 | 33.2 | 0.0 | 3.0 | - | - | - | - | - | - | 3.90M | 0.13 | 98 | 2.5 | 9 |
| haiku-v3 | 2 | 33.2 | 0.0 | 3.5 | - | - | - | - | - | - | 3.55M | 0.12 | 90 | 1.0 | 7 |
| opus-v4 | 2 | 34.0 | 0.0 | 4.0 | - | - | - | - | - | - | 1.32M | 1.99 | 39 | 0.0 | 5 |
| haiku-v4 | 2 | 33.2 | 0.0 | 4.0 | - | - | - | - | - | - | 3.05M | 0.11 | 80 | 1.0 | 7 |
| opus-v1 | 1 | 34.0 | 0.0 | 3.0 | - | - | - | - | - | - | 1.36M | 2.00 | 41 | 0.0 | 6 |
| opus-v5 | 1 | 34.0 | 0.0 | 3.0 | 15.2 | 1.0 | 1.0 | 2.2 | 4.0 | 1.0 | 2.62M | 3.70 | 74 | 0.0 | 9 |
| haiku-v5 | 1 | 33.0 | 1.0 | 4.0 | 15.2 | 0.0 | 1.0 | 2.0 | 5.0 | 1.0 | 4.87M | 0.19 | 133 | 2.0 | 11 |
| opus-v4-r5 | 1 | - | - | - | 3.5 | 5.0 | 1.0 | - | - | - | 0.96M | 1.33 | 22 | 0.0 | 4 |
| haiku-v4-r5 | 1 | - | - | - | 6.0 | 6.0 | 1.0 | - | - | - | 1.57M | 0.06 | 27 | 0.0 | 3 |
| opus-v6 | 1 | 33.0 | 0.0 | 4.0 | 15.2 | 0.0 | 1.0 | 13.5 | 0.0 | 1.0 | 2.32M | 3.53 | 65 | 0.0 | 12 |
| haiku-v6 | 1 | 32.8 | 0.0 | 4.0 | 14.8 | 0.0 | 1.0 | 12.5 | 1.0 | 1.0 | 4.40M | 0.18 | 113 | 2.0 | 13 |

## Agent tokens per session by task (thousands, mean over repetitions)

| Arm | K1 | K2 | K3 | K4 | K5 | K6 | C1 | C2 | C3 | C4 | C5 | C6 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| haiku-v1 | 927 | 556 | 458 | 510 | - | - | 330 | 357 | 241 | 179 | - | - |
| haiku-grep | 2441 | 1327 | 472 | 1638 | - | - | 616 | 565 | 363 | 643 | - | - |
| opus-grep | 877 | 369 | 961 | 1096 | - | - | 505 | 444 | 399 | 397 | - | - |
| opus-v2 | 138 | 164 | 152 | 147 | - | - | 179 | 242 | 204 | 104 | - | - |
| haiku-v2 | 1060 | 795 | 330 | 575 | - | - | 268 | 302 | 301 | 273 | - | - |
| haiku-v3 | 1263 | 422 | 349 | 405 | - | - | 311 | 322 | 274 | 200 | - | - |
| opus-v4 | 132 | 197 | 165 | 175 | - | - | 191 | 211 | 140 | 105 | - | - |
| haiku-v4 | 858 | 473 | 347 | 355 | - | - | 316 | 290 | 268 | 137 | - | - |
| opus-v1 | 155 | 222 | 143 | 132 | - | - | 215 | 220 | 138 | 136 | - | - |
| opus-v5 | 112 | 244 | 162 | 152 | 215 | 492 | 261 | 257 | 175 | 135 | 246 | 169 |
| haiku-v5 | 418 | 373 | 326 | 286 | 427 | 1052 | 362 | 460 | 365 | 158 | 324 | 316 |
| opus-v4-r5 | - | - | - | - | 444 | - | - | - | - | - | 515 | - |
| haiku-v4-r5 | - | - | - | - | 1270 | - | - | - | - | - | 305 | - |
| opus-v6 | 113 | 188 | 179 | 175 | 243 | 342 | 177 | 185 | 180 | 136 | 225 | 174 |
| haiku-v6 | 192 | 261 | 524 | 501 | 342 | 644 | 364 | 327 | 121 | 117 | 464 | 545 |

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
| opus-v5 | 1 | C1 | yes | rmse 0.02605 | 0.02904 |  | 7 | 0 | 0.35 |
| opus-v5 | 1 | C2 | yes | auroc 0.7745 | 0.7073 |  | 8 | 0 | 0.34 |
| opus-v5 | 1 | C4 | yes | rmse 0.3149 | 1.813 | mps | 4 | 0 | 0.20 |
| opus-v5 | 1 | C3 | no | mase 0.7584 | 0.5664 |  | 5 | 0 | 0.25 |
| opus-v5 | 1 | C5 | yes | statuses ok/alert | 0 | out-of-fold in report | 7 | 0 | 0.27 |
| haiku-v5 | 1 | C1 | yes | rmse 0.02605 | 0.02904 |  | 11 | 0 | 0.01 |
| haiku-v5 | 1 | C2 | yes | auroc 0.7744 | 0.7073 |  | 15 | 1 | 0.02 |
| haiku-v5 | 1 | C3 | yes | mase 0.5185 | 0.5664 |  | 10 | 1 | 0.01 |
| haiku-v5 | 1 | C4 | yes | rmse 0.3149 | 1.813 | mps | 5 | 0 | 0.01 |
| haiku-v5 | 1 | C5 | yes | statuses ok/alert | 0 | out-of-fold in report | 9 | 0 | 0.01 |
| opus-v4-r5 | 1 | C5 | yes | statuses ok/alert | 0 | out-of-fold in report | 12 | 0 | 0.74 |
| haiku-v4-r5 | 1 | C5 | yes | statuses ok/alert | 0 | out-of-fold in report | 7 | 0 | 0.02 |
| opus-v6 | 1 | C1 | yes | rmse 0.02631 | 0.02904 |  | 5 | 0 | 0.27 |
| opus-v5 | 1 | C6 | yes | answers price down/discount up/weather none | 0 |  | 5 | 0 | 0.23 |
| haiku-v6 | 1 | C1 | yes | rmse 0.02642 | 0.02904 |  | 10 | 2 | 0.02 |
| haiku-v5 | 1 | C6 | yes | answers price down/discount up/weather none | 0 |  | 9 | 0 | 0.01 |
| haiku-v6 | 1 | C2 | yes | auroc 0.7744 | 0.7073 |  | 8 | 0 | 0.02 |
| haiku-v6 | 1 | C3 | yes | mase 0.5185 | 0.5664 |  | 5 | 0 | 0.01 |
| haiku-v6 | 1 | C4 | yes | rmse 0.3149 | 1.813 | mps | 4 | 0 | 0.01 |
| opus-v6 | 1 | C2 | yes | auroc 0.7749 | 0.7073 |  | 5 | 0 | 0.32 |
| opus-v6 | 1 | C3 | yes | mase 0.5185 | 0.5664 |  | 5 | 0 | 0.28 |
| opus-v6 | 1 | C4 | yes | rmse 0.3149 | 1.813 | mps | 4 | 0 | 0.21 |
| haiku-v6 | 1 | C6 | yes | answers price down/discount up/weather none | 0 |  | 14 | 0 | 0.02 |
| opus-v6 | 1 | C5 | yes | statuses ok/alert | 0 | out-of-fold in report | 6 | 0 | 0.29 |
| haiku-v6 | 1 | C5 | yes | statuses ok/alert | 0 | out-of-fold in report | 11 | 0 | 0.02 |
| opus-v6 | 1 | C6 | yes | answers price down/discount up/weather none | 0 |  | 5 | 0 | 0.25 |

## Questions by arm (mean score over repetitions)

| Question | haiku-v1 | haiku-grep | opus-grep | opus-v2 | haiku-v2 | haiku-v3 | opus-v4 | haiku-v4 | opus-v1 | opus-v5 | haiku-v5 | opus-v4-r5 | haiku-v4-r5 | opus-v6 | haiku-v6 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Q01 | 1.00 | 0.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | - | - | 1.00 | 1.00 |
| Q02 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | - | - | 1.00 | 1.00 |
| Q03 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0.88 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | - | - | 1.00 | 1.00 |
| Q04 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | - | - | 1.00 | 1.00 |
| Q05 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | - | - | 1.00 | 1.00 |
| Q06 | 1.00 | 0.38 | 0.38 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | - | - | 1.00 | 1.00 |
| Q07 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | - | - | 1.00 | 1.00 |
| Q08 | 1.00 | 0.75 | 1.00 | 1.00 | 0.88 | 0.75 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | - | - | 1.00 | 1.00 |
| Q09 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | - | - | 1.00 | 1.00 |
| Q10 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | - | - | 1.00 | 1.00 |
| Q11 | 1.00 | 0.00 | 0.50 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | - | - | 1.00 | 1.00 |
| Q12 | 1.00 | 0.00 | 0.50 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | - | - | 1.00 | 1.00 |
| Q13 | 1.00 | 0.50 | 0.50 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | - | - | 1.00 | 1.00 |
| Q14 | 1.00 | 0.75 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | - | - | 1.00 | 1.00 |
| Q15 | 1.00 | 0.25 | 0.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | - | - | 1.00 | 1.00 |
| Q16 | 1.00 | 0.00 | 0.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | - | - | 1.00 | 1.00 |
| Q17 | 1.00 | 0.12 | 0.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | - | - | 1.00 | 1.00 |
| Q18 | 1.00 | 0.00 | 0.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | - | - | 0.50 | 0.25 |
| Q19 | 1.00 | 0.75 | 0.75 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | - | - | 1.00 | 1.00 |
| Q20 | 1.00 | 0.00 | 0.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | - | - | 1.00 | 0.75 |
| Q21 | 0.50 | 0.00 | 0.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | - | - | 1.00 | 1.00 |
| Q22 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | - | - | 1.00 | 1.00 |
| Q23 | 1.00 | 0.25 | 0.25 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | - | - | 1.00 | 1.00 |
| Q24 | 1.00 | 0.00 | 0.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | - | - | 1.00 | 0.75 |
| Q25 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | - | - | 1.00 | 1.00 |
| Q26 | 1.00 | 0.75 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | - | - | 1.00 | 1.00 |
| Q27 | 1.00 | 0.88 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | - | - | 0.50 | 1.00 |
| Q28 | 1.00 | 0.50 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | - | - | 1.00 | 1.00 |
| Q29 | 1.00 | 0.00 | 0.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | - | - | 1.00 | 1.00 |
| Q30 | 1.00 | 0.00 | 0.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | - | - | 1.00 | 1.00 |
| Q31 | 1.00 | 0.00 | 0.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | - | - | 1.00 | 1.00 |
| Q32 | 1.00 | 0.00 | 0.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | - | - | 1.00 | 1.00 |
| Q33 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | - | - | 1.00 | 1.00 |
| Q34 | 0.12 | 0.12 | 0.25 | 1.00 | 0.38 | 0.62 | 1.00 | 0.25 | 1.00 | 1.00 | 0.00 | - | - | 1.00 | 1.00 |
| Q35 | - | - | - | - | - | - | - | - | - | 1.00 | 1.00 | 0.50 | 0.50 | 1.00 | 1.00 |
| Q36 | - | - | - | - | - | - | - | - | - | 1.00 | 1.00 | 0.00 | 1.00 | 1.00 | 1.00 |
| Q37 | - | - | - | - | - | - | - | - | - | 1.00 | 1.00 | 0.00 | 0.50 | 1.00 | 1.00 |
| Q38 | - | - | - | - | - | - | - | - | - | 1.00 | 1.00 | 0.25 | 0.25 | 1.00 | 0.50 |
| Q39 | - | - | - | - | - | - | - | - | - | 1.00 | 0.75 | 0.00 | 0.25 | 1.00 | 1.00 |
| Q40 | - | - | - | - | - | - | - | - | - | 1.00 | 1.00 | 0.50 | 0.50 | 1.00 | 1.00 |
| Q41 | - | - | - | - | - | - | - | - | - | 1.00 | 1.00 | 0.00 | 0.00 | 1.00 | 1.00 |
| Q42 | - | - | - | - | - | - | - | - | - | 1.00 | 1.00 | 0.00 | 0.25 | 1.00 | 1.00 |
| Q43 | - | - | - | - | - | - | - | - | - | 1.00 | 1.00 | 0.00 | 0.50 | 1.00 | 1.00 |
| Q44 | - | - | - | - | - | - | - | - | - | 1.00 | 1.00 | 0.25 | 0.25 | 1.00 | 1.00 |
| Q45 | - | - | - | - | - | - | - | - | - | 1.00 | 0.75 | 0.50 | 0.50 | 1.00 | 1.00 |
| Q46 | - | - | - | - | - | - | - | - | - | 0.25 | 0.75 | 0.50 | 0.25 | 0.50 | 0.50 |
| Q47 | - | - | - | - | - | - | - | - | - | 1.00 | 1.00 | 0.00 | 0.25 | 0.75 | 0.75 |
| Q48 | - | - | - | - | - | - | - | - | - | 1.00 | 1.00 | 0.50 | 0.50 | 1.00 | 1.00 |
| Q49 | - | - | - | - | - | - | - | - | - | 1.00 | 1.00 | 0.00 | 0.00 | 1.00 | 1.00 |
| Q50 | - | - | - | - | - | - | - | - | - | 1.00 | 1.00 | 0.50 | 0.50 | 1.00 | 1.00 |
| Q51 | - | - | - | - | - | - | - | - | - | 0.00 | 0.00 | - | - | 1.00 | 1.00 |
| Q52 | - | - | - | - | - | - | - | - | - | 0.00 | 0.00 | - | - | 1.00 | 1.00 |
| Q53 | - | - | - | - | - | - | - | - | - | 0.00 | 0.00 | - | - | 1.00 | 1.00 |
| Q54 | - | - | - | - | - | - | - | - | - | 0.00 | 0.00 | - | - | 1.00 | 1.00 |
| Q55 | - | - | - | - | - | - | - | - | - | 0.25 | 0.00 | - | - | 1.00 | 1.00 |
| Q56 | - | - | - | - | - | - | - | - | - | 0.00 | 0.00 | - | - | 1.00 | 0.50 |
| Q57 | - | - | - | - | - | - | - | - | - | 0.00 | 0.00 | - | - | 1.00 | 1.00 |
| Q58 | - | - | - | - | - | - | - | - | - | 0.50 | 0.00 | - | - | 1.00 | 1.00 |
| Q59 | - | - | - | - | - | - | - | - | - | 0.25 | 0.50 | - | - | 1.00 | 1.00 |
| Q60 | - | - | - | - | - | - | - | - | - | 0.00 | 0.00 | - | - | 1.00 | 1.00 |
| Q61 | - | - | - | - | - | - | - | - | - | 0.25 | 0.25 | - | - | 1.00 | 1.00 |
| Q62 | - | - | - | - | - | - | - | - | - | 0.25 | 0.25 | - | - | 1.00 | 1.00 |
| Q63 | - | - | - | - | - | - | - | - | - | 0.00 | 0.00 | - | - | 0.50 | 0.00 |
| Q64 | - | - | - | - | - | - | - | - | - | 0.75 | 1.00 | - | - | 1.00 | 1.00 |

## Skill files read (Read calls, all repetitions)

- haiku-v1: tabular.md 13, tabular.py 11, backtest.md 10, SKILL.md (Skill tool) 9, SKILL.md 7, forecast.md 7, route.md 6, tune.md 5, limits.md 4, ops.md 4, relational.md 3, forecast.py 3, capabilities.json 2, explain.md 2, output/classification.txt 2, guards.py 2, panel_forecast.py 1, classification.py 1, explore.md 1, relational.py 1, manual.html 1, output/panel_forecast.txt 1, output/regression.txt 1, output/timeseries.txt 1, output/tuning.txt 1, timeseries.py 1
- opus-v2: SKILL.md (Skill tool) 8, ops.md 3, tabular.py 3, explore.md 2, limits.md 2, route.md 2, tabular.md 2, explain.md 1, tune.md 1, capabilities.json 1, panel_forecast.py 1, relational.md 1, classification.py 1, forecast.md 1, forecast.py 1, timeseries.py 1, regression.py 1
- haiku-v2: SKILL.md (Skill tool) 8, SKILL.md 7, tabular.md 7, tabular.py 7, forecast.md 6, route.md 6, backtest.md 4, guards.py 3, output/classification.txt 3, forecast.py 3, explain.md 2, explore.md 2, tune.md 2, ops.md 2, relational.md 2, panel_forecast.py 2, output/timeseries.txt 2, output/tuning.txt 2, limits.md 2, timeseries.py 2, output/panel_forecast.txt 2, regression.py 2, classification.py 2, relational.py 1, manual.html 1, output/regression.txt 1, capabilities.json 1
- haiku-v3: SKILL.md (Skill tool) 9, SKILL.md 7, tabular.py 7, tabular.md 4, forecast.py 4, limits.md 3, guards.py 2, panel_forecast.py 2, backtest.md 2, classification.py 2, regression.py 2, forecast.md 2, timeseries.py 2, explore.md 1, ops.md 1, capabilities.json 1, manual.html 1, relational.md 1, tune.md 1, output/panel_forecast.txt 1, route.md 1
- opus-v4: SKILL.md (Skill tool) 16, SKILL.md 8, tabular.py 6, explain.md 4, tune.md 4, explore.md 4, ops.md 3, limits.md 2, tabular.md 2, panel_forecast.py 2, classification.py 2, forecast.py 2, timeseries.py 2, regression.py 2, relational.md 1, capabilities.py 1, forecast.md 1
- haiku-v4: tabular.md 9, SKILL.md 8, forecast.md 8, tabular.py 8, SKILL.md (Skill tool) 8, backtest.md 7, limits.md 5, route.md 4, guards.py 4, capabilities.py 4, explain.md 3, ops.md 3, forecast.py 3, tune.md 2, relational.md 2, capabilities.json 2, explore.md 2, panel_forecast.py 2, regression.py 2, classification.py 1
- opus-v1: SKILL.md (Skill tool) 8, tabular.md 6, forecast.md 4, route.md 4, tabular.py 4, backtest.md 3, tune.md 2, limits.md 2, ops.md 2, explain.md 1, explore.md 1, manual.html 1, relational.md 1, panel_forecast.py 1, classification.py 1, forecast.py 1, timeseries.py 1, regression.py 1
- opus-v5: SKILL.md (Skill tool) 12, SKILL.md 6, tabular.py 6, explain.md 5, tabular.md 4, explore.md 4, relational.md 3, tune.md 3, capabilities.py 3, ops.md 2, regression.py 2, capabilities.json 1, forecast.md 1, panel_forecast.py 1, classification.py 1, limits.md 1, forecast.py 1, timeseries.py 1, backtest.md 1, manual.html 1
- haiku-v5: SKILL.md 7, tabular.py 6, SKILL.md (Skill tool) 6, tabular.md 4, capabilities.py 4, regression.py 3, explore.md 2, tune.md 2, output/regression.txt 2, output/tuning.txt 2, panel_forecast.py 2, forecast.py 2, limits.md 1, output/classification.txt 1, output/panel_forecast.txt 1, output/timeseries.txt 1, backtest.md 1, manual.html 1, classification.py 1, forecast.md 1, explain.md 1
- opus-v4-r5: SKILL.md 2, SKILL.md (Skill tool) 2, tabular.py 2, forecast.py 1, limits.md 1, manual.html 1, capabilities.py 1, explain.md 1, explore.md 1, regression.py 1
- haiku-v4-r5: explore.md 2, regression.py 2, tabular.md 2, SKILL.md (Skill tool) 1, tabular.py 1, SKILL.md 1, capabilities.json 1, explain.md 1, limits.md 1, manual.html 1, route.md 1
- opus-v6: SKILL.md (Skill tool) 12, SKILL.md 6, explore.md 4, forecast.md 4, tune.md 4, explain.md 4, ops.md 3, tabular.md 3, tabular.py 3, backtest.md 2, relational.md 2, capabilities.py 2, regression.py 2, route.md 1, manual.html 1, panel_forecast.py 1, classification.py 1, forecast.py 1, timeseries.py 1
- haiku-v6: SKILL.md (Skill tool) 7, SKILL.md 6, tabular.md 6, tabular.py 5, capabilities.py 4, forecast.md 3, backtest.md 3, limits.md 2, explain.md 2, regression.py 2, tuning.py 1, panel_forecast.py 1, forecast.py 1, manual.html 1, classification.py 1, timeseries.py 1

## Paths outside the workspace and the venv

- opus-v4 K2: `/Users/jay/.claude/projects/-Users-jay--claude-jobs-182ac890-tmp-bench-ws-opus-v4-r1-K2/cbc1cff3-f8da-48ef-b3d9-6cbf86cd7dba/tool-results/bzesh2fsn.txt`
- opus-grep K4: `/Users/jay/.claude/projects/-Users-jay--claude-jobs-182ac890-tmp-bench-ws-opus-grep-r2-K4/memory/`
- opus-v4-r5 K5: `/Users/jay/.claude/projects/-Users-jay--claude-jobs-182ac890-tmp-bench-ws-opus-v4-r1-K5/b36911ae-6461-4d19-bd1e-906131244b6b/tool-results/bou0gdtke.txt`
- opus-v6 K5: `/Users/jay/.claude/projects/-Users-jay--claude-jobs-182ac890-tmp-bench-ws-opus-v6-r1-K5/48779915-621a-4112-bf1a-0495cc235364/tool-results/bxyfhr97i.txt`
- opus-v6 K6: `/Users/jay/.claude/projects/-Users-jay--claude-jobs-182ac890-tmp-bench-ws-opus-v6-r1-K6/1aae60a9-220a-4a03-9f0f-2606660d5d90/tool-results/bx1ptslui.txt`
- opus-v5 K6: `/Users/jay/.claude/projects/-Users-jay--claude-jobs-182ac890-tmp-bench-ws-opus-v5-r1-K6/4a86c538-691d-4b2e-97ca-f75e20072028/tool-results/bu69dxjzr.txt`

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
- Round 5 (2026-11-30, after grill round 5): 16 new questions (batch K5) taken from the reviewers' hard items, with keys from the round-5 claims and records, and coding task C5 (fit, write a report an expert can use, check two later batches, one drifted). v5 is the skill at 3fe5b82 (before the K1-26 r3/r4 monitor change and the time-series pick rule); the v4 skill ran K5 and C5 only, as opus-v4-r5 and haiku-v4-r5. One repetition each.
- K5: v5 scored 15.2 of 16 with Opus and with Haiku; v4 scored 3.5 (Opus) and 6.0 (Haiku), with 5 and 6 answers that contradicted the keys: v4 quoted its old wording (slope errors of 10 to 90 percent, unseen categories safe, MPS the same as CPU) or did not know (the range cap, one estimator and outliers, the monitor, the report). Opus v5's miss was Q46: the K1-08 size numbers sit in the untested section, and it said medium was not measured.
- C5: every arm returned the right verdicts (the planted drift was strong). The v5 sessions used tools/report.py (pages of 180 to 200 KB with out-of-fold scores against baselines); v4 wrote pages of 8 to 28 KB; Opus v4 spent $0.74 and 200 s on it against $0.27 and 57 s for Opus v5.
- Opus v5 missed C3 (0.758 against the 0.566 bar): it picked Chronos-2 alone on its own validation origins by the lowest mean (0.308 against 0.342 with the lead), as examples/timeseries.py then did; Haiku v5 used chronos2_lead and passed (0.518). After the round the example and explore.md changed to a default fixed in advance that another candidate replaces only by a paired gain of more than 2 SE (K0-09 r8), the reviewers' finding 19.
- Round 6 (2026-11-30, the round-5 deferred list): 14 new questions (batch K6) keyed to the round-6 records (placebo bands, per-line baselines, duplicates, the wrapper defaults, relational settings, the break, model size, gradients, multiplicity control) and coding task C6 (say up, down or none for three drivers; weather has no effect). v6 is the skill at 151f843 and ran every batch and task once; v5 ran K6 and C6 only. The first v5 K6 and C6 sessions got the skill one folder too deep (not installed) and are relabelled pilot; they were rerun.
- K6: v6 scored 13.5 (Opus) and 12.5 (Haiku) of 14, v5 2.2 and 2.0 with 4 and 5 answers that contradicted the keys. v6's weakest item was Q63 (how a claim counts as verified): the multiplicity gate was described only in the harness, so SKILL.md now says it.
- C6: every arm got all three directions right. v5 agents built their own nulls (Opus: a permutation refit; Haiku: bootstrap intervals); v6 used sign_check's placebo band and tabular.gradients.
- Old items: v6 scored 33.0 (Opus) and 32.8 (Haiku) of 34 against 34.0 and 33.0 for v5, and 15.2 and 14.8 of 16 on K5. Most of the drop is on questions whose keys predate round 6 (Q18 size, Q20 and Q47 relational, Q24 bands, Q46): v6 quoted the newer measurements and the graders gave half credit. The keys were not changed after the run. Q27 (Opus left out the offline grammar check) and Q38 (Haiku left out the validation step) are real misses.
- Coding: v6 passed all six tasks with both models; Opus v6 passed C3 (0.519 against the 0.566 bar), which Opus v5 had failed by picking the lowest validation mean. Cost per full run (12 sessions): Opus v6 $3.53, Haiku v6 $0.18.
