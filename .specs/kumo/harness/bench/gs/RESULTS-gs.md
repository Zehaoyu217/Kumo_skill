# Kumo skill on a real series: Goldman Sachs FICC + Equities net revenues

Compiled by `gsbench.py report` from `results/*.jsonl`. Each session is a headless Claude Code run in an empty workspace holding the history to an origin and the market drivers of the next 12 quarters; the actual revenues of those quarters are hidden. MASE divides the mean absolute error by the history's mean absolute four-quarter change (the in-sample seasonal-naive error), so 1.0 is that naive forecast's own history error.

Arms named `...-after` hold the Sonnet sessions that ended after 2026-12-02 17:00 UTC. From then on every Sonnet session worked differently on the same build, with the same prompt, client version and effort on the wire: compare `sonnet-v11` with `sonnet-v11-after` in the steps table. Their transcripts carry a launch marker that no earlier Sonnet transcript has (`regime.py`); Opus sessions did not change. An `-after` arm is comparable only with other `-after` arms.

Arms named `...-day2` are Opus control reruns of 2026-12-03 (no skill, v14), the day of the v15 and v16 Opus sessions. Graded beside sessions of the day before, Opus sessions of that day score lower on D6 on every build (`regime.py`), so the day's builds are compared with the day's controls.

## Tasks and the simple forecasts every session is compared with

| Task | History to | Rows | Test | Scale ($M) | naive MASE / MAPE | seasonal_naive MASE / MAPE | mean_4q MASE / MAPE | mean_8q MASE / MAPE |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| G1 | 2012Q4 | 56 | 2013Q1 to 2015Q4 | 1553 | 0.54 / 24% | 0.49 / 22% | 0.61 / 28% | 0.57 / 26% |
| G2 | 2015Q4 | 68 | 2016Q1 to 2018Q4 | 1382 | 0.44 / 18% | 0.50 / 21% | 0.41 / 20% | 0.41 / 20% |
| G3 | 2019Q4 | 84 | 2020Q1 to 2022Q4 | 1224 | 1.85 / 36% | 1.67 / 33% | 1.67 / 32% | 1.80 / 35% |
| G4 | 2023Q3 | 99 | 2023Q4 to 2026Q3 | 1220 | 1.45 / 20% | 1.55 / 21% | 1.71 / 24% | 1.61 / 23% |

## The submitted forecast (revenue_pred): MASE by task (hidden 12 quarters)

| Arm | G1 | G2 | G3 | G4 | Mean | 1-4 | 5-8 | 9-12 | MAPE 1-4 | MAPE 5-8 | MAPE 9-12 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| sonnet-v7 | 0.51 | 0.46 | 1.78 | 1.57 | 1.08 | 0.72 | 0.96 | 1.55 | 20% | 25% | 30% |
| opus-v7 | 0.43 | 0.32 | 1.87 | 1.37 | 1.00 | 0.67 | 0.87 | 1.45 | 19% | 21% | 26% |
| sonnet-none | 0.68 | 0.50 | 1.77 | 1.40 | 1.09 | 0.78 | 0.97 | 1.51 | 23% | 26% | 32% |
| opus-none | 0.45 | 0.40 | 1.55 | 1.44 | 0.96 | 0.55 | 0.91 | 1.42 | 16% | 24% | 27% |
| sonnet-v8 | 0.58 | 0.67 | 1.57 | 1.75 | 1.14 | 0.69 | 1.01 | 1.73 | 19% | 28% | 36% |
| opus-v8 | 0.50 | 0.34 | 1.65 | 1.21 | 0.92 | 0.61 | 0.76 | 1.40 | 17% | 21% | 29% |
| sonnet-v9 | 0.53 | 0.92 | 1.36 | 1.73 | 1.14 | 0.64 | 1.02 | 1.75 | 18% | 30% | 38% |
| opus-v9 | 0.57 | 0.37 | 1.64 | 1.53 | 1.03 | 0.62 | 0.88 | 1.57 | 18% | 23% | 31% |
| opus-v10 | 0.38 | 0.33 | 1.39 | 1.64 | 0.94 | 0.53 | 0.76 | 1.52 | 14% | 19% | 28% |
| sonnet-v10 | 0.51 | 0.44 | 1.43 | 1.85 | 1.06 | 0.72 | 0.92 | 1.53 | 20% | 23% | 29% |
| sonnet-v11 | 0.57 | 0.44 | 1.80 | 1.86 | 1.17 | 0.72 | 1.01 | 1.77 | 19% | 25% | 37% |
| opus-v11 | 0.58 | 0.41 | 1.45 | 1.26 | 0.92 | 0.63 | 0.73 | 1.41 | 19% | 20% | 29% |
| opus-v12 | 0.57 | 0.53 | 1.81 | 1.49 | 1.10 | 0.68 | 0.95 | 1.67 | 20% | 26% | 33% |
| opus-v13 | 0.39 | 0.42 | 1.06 | 1.36 | 0.81 | 0.50 | 0.63 | 1.29 | 15% | 17% | 24% |
| opus-v14 | 0.62 | 0.40 | 1.72 | 1.42 | 1.04 | 0.70 | 0.88 | 1.54 | 21% | 24% | 30% |
| opus-v15 | 0.57 | 0.66 | 1.85 | 1.28 | 1.09 | 0.72 | 0.94 | 1.60 | 21% | 27% | 34% |
| opus-v16 | 0.43 | 0.41 | 1.23 | 1.69 | 0.94 | 0.58 | 0.79 | 1.45 | 17% | 20% | 27% |
| opus-v14-day2 | 0.57 | 0.70 | 1.33 | 1.34 | 0.98 | 0.63 | 0.81 | 1.52 | 19% | 24% | 31% |
| opus-none-day2 | 0.57 | 0.55 | 1.93 | 1.65 | 1.17 | 0.70 | 1.11 | 1.70 | 19% | 30% | 35% |
| sonnet-v12-after | 0.50 | 0.40 | 1.44 | 1.40 | 0.93 | 0.54 | 0.81 | 1.45 | 16% | 21% | 28% |
| sonnet-v11-after | 0.40 | 0.69 | 1.82 | 1.72 | 1.16 | 0.73 | 1.05 | 1.68 | 21% | 28% | 33% |
| sonnet-v13-after | 0.43 | 0.50 | 1.68 | 1.37 | 0.99 | 0.64 | 0.87 | 1.47 | 18% | 23% | 29% |
| sonnet-none-after | 0.46 | 0.59 | 1.66 | 1.11 | 0.96 | 0.65 | 0.86 | 1.37 | 18% | 25% | 28% |
| sonnet-v14-after | 0.53 | 0.66 | 1.68 | 1.34 | 1.05 | 0.64 | 0.95 | 1.57 | 19% | 27% | 32% |
| sonnet-v15-after | 0.49 | 0.47 | 1.66 | 1.40 | 1.01 | 0.65 | 0.87 | 1.49 | 18% | 23% | 29% |
| sonnet-v16-after | 0.33 | 0.40 | 1.25 | 1.47 | 0.86 | 0.49 | 0.72 | 1.38 | 14% | 18% | 25% |
| (naive) | 0.54 | 0.44 | 1.85 | 1.45 | 1.07 | 0.79 | 0.82 | 1.59 | 22% | 19% | 32% |
| (seasonal_naive) | 0.49 | 0.50 | 1.67 | 1.55 | 1.05 | 0.69 | 0.95 | 1.52 | 20% | 24% | 28% |
| (mean_4q) | 0.61 | 0.41 | 1.67 | 1.71 | 1.10 | 0.70 | 0.95 | 1.65 | 19% | 25% | 34% |
| (mean_8q) | 0.57 | 0.41 | 1.80 | 1.61 | 1.10 | 0.71 | 0.94 | 1.64 | 19% | 24% | 34% |

## The best Kumo-model forecast (kumo_pred): MASE by task (hidden 12 quarters)

| Arm | G1 | G2 | G3 | G4 | Mean | 1-4 | 5-8 | 9-12 | MAPE 1-4 | MAPE 5-8 | MAPE 9-12 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| sonnet-v7 | 0.55 | 0.45 | 2.03 | 1.56 | 1.15 | 0.79 | 1.06 | 1.59 | 21% | 28% | 31% |
| opus-v7 | 0.48 | 0.27 | 1.87 | 1.38 | 1.00 | 0.70 | 0.78 | 1.51 | 20% | 19% | 27% |
| sonnet-none | 0.59 | 0.53 | 1.84 | 1.40 | 1.09 | 0.78 | 0.96 | 1.53 | 22% | 26% | 33% |
| opus-none | 0.45 | 0.51 | 1.43 | 1.31 | 0.93 | 0.52 | 0.90 | 1.37 | 15% | 25% | 27% |
| sonnet-v8 | 0.66 | 1.31 | 1.44 | 1.80 | 1.30 | 0.72 | 1.16 | 2.03 | 21% | 36% | 47% |
| opus-v8 | 0.53 | 0.33 | 1.49 | 1.02 | 0.85 | 0.65 | 0.61 | 1.28 | 19% | 17% | 26% |
| sonnet-v9 | 0.57 | 1.47 | 0.97 | 1.81 | 1.21 | 0.68 | 1.07 | 1.87 | 21% | 35% | 44% |
| opus-v9 | 0.54 | 0.37 | 1.59 | 1.62 | 1.03 | 0.65 | 0.84 | 1.59 | 19% | 21% | 31% |
| opus-v10 | 0.39 | 0.33 | 1.13 | 1.58 | 0.86 | 0.43 | 0.61 | 1.53 | 13% | 15% | 28% |
| sonnet-v10 | 0.51 | 0.76 | 1.06 | 2.02 | 1.09 | 0.66 | 0.99 | 1.61 | 17% | 27% | 35% |
| sonnet-v11 | 0.53 | 0.57 | 1.93 | 2.07 | 1.27 | 0.79 | 1.11 | 1.93 | 21% | 27% | 40% |
| opus-v11 | 0.58 | 0.34 | 1.07 | 1.20 | 0.80 | 0.59 | 0.53 | 1.27 | 18% | 16% | 25% |
| opus-v12 | 0.56 | 0.58 | 1.83 | 1.54 | 1.13 | 0.68 | 0.95 | 1.76 | 20% | 27% | 35% |
| opus-v13 | 0.59 | 0.36 | 1.06 | 1.15 | 0.79 | 0.53 | 0.57 | 1.28 | 16% | 17% | 26% |
| opus-v14 | 0.69 | 0.31 | 1.59 | 1.32 | 0.98 | 0.70 | 0.79 | 1.46 | 21% | 22% | 28% |
| opus-v15 | 0.45 | 0.97 | 0.98 | 1.04 | 0.86 | 0.61 | 0.68 | 1.30 | 19% | 24% | 28% |
| opus-v16 | 0.68 | 0.33 | 0.97 | 2.01 | 1.00 | 0.74 | 0.80 | 1.46 | 23% | 20% | 26% |
| opus-v14-day2 | 0.63 | 1.01 | 0.97 | 1.16 | 0.94 | 0.71 | 0.70 | 1.42 | 23% | 25% | 31% |
| opus-none-day2 | 0.73 | 0.65 | 2.19 | 1.17 | 1.18 | 0.76 | 1.07 | 1.72 | 21% | 32% | 39% |
| sonnet-v12-after | 0.59 | 0.35 | 1.20 | 1.99 | 1.03 | 0.55 | 0.90 | 1.65 | 17% | 22% | 31% |
| sonnet-v11-after | 0.47 | 0.98 | 1.82 | 1.74 | 1.25 | 0.72 | 1.18 | 1.86 | 21% | 34% | 38% |
| sonnet-v13-after | 0.48 | 0.57 | 1.68 | 1.20 | 0.98 | 0.68 | 0.82 | 1.45 | 19% | 24% | 31% |
| sonnet-none-after | 0.54 | 0.97 | 1.64 | 1.25 | 1.10 | 0.67 | 1.00 | 1.63 | 19% | 30% | 37% |
| sonnet-v14-after | 0.59 | 0.91 | 1.52 | 1.16 | 1.04 | 0.62 | 0.86 | 1.66 | 19% | 29% | 36% |
| sonnet-v15-after | 0.61 | 0.65 | 1.44 | 1.12 | 0.96 | 0.63 | 0.72 | 1.51 | 18% | 22% | 33% |
| sonnet-v16-after | 0.42 | 0.34 | 0.90 | 1.45 | 0.78 | 0.44 | 0.60 | 1.30 | 13% | 16% | 24% |
| (naive) | 0.54 | 0.44 | 1.85 | 1.45 | 1.07 | 0.79 | 0.82 | 1.59 | 22% | 19% | 32% |
| (seasonal_naive) | 0.49 | 0.50 | 1.67 | 1.55 | 1.05 | 0.69 | 0.95 | 1.52 | 20% | 24% | 28% |
| (mean_4q) | 0.61 | 0.41 | 1.67 | 1.71 | 1.10 | 0.70 | 0.95 | 1.65 | 19% | 25% | 34% |
| (mean_8q) | 0.57 | 0.41 | 1.80 | 1.61 | 1.10 | 0.71 | 0.94 | 1.64 | 19% | 24% | 34% |

## The floor: sessions whose submitted forecast was no worse than each simple forecast

| Arm | Sessions | naive | seasonal naive | mean of 4 quarters | mean of 8 quarters | all four | Submitted = Kumo |
| --- | --- | --- | --- | --- | --- | --- | --- |
| sonnet-v7 | 8 | 5 | 4 | 3 | 4 | 2 | 0 |
| opus-v7 | 8 | 7 | 6 | 6 | 7 | 6 | 3 |
| sonnet-none | 8 | 4 | 2 | 2 | 3 | 1 | 2 |
| opus-none | 8 | 6 | 8 | 7 | 7 | 6 | 1 |
| sonnet-v8 | 8 | 3 | 2 | 3 | 3 | 1 | 0 |
| opus-v8 | 8 | 7 | 6 | 7 | 7 | 6 | 0 |
| sonnet-v9 | 4 | 2 | 1 | 2 | 2 | 1 | 0 |
| opus-v9 | 4 | 2 | 3 | 4 | 4 | 2 | 0 |
| opus-v10 | 4 | 3 | 3 | 4 | 3 | 3 | 0 |
| sonnet-v10 | 4 | 2 | 2 | 2 | 2 | 1 | 0 |
| sonnet-v11 | 4 | 1 | 1 | 1 | 1 | 0 | 0 |
| opus-v11 | 4 | 3 | 3 | 3 | 3 | 2 | 0 |
| opus-v12 | 4 | 1 | 1 | 2 | 1 | 0 | 0 |
| opus-v13 | 4 | 4 | 4 | 3 | 3 | 3 | 1 |
| opus-v14 | 4 | 3 | 2 | 2 | 3 | 2 | 0 |
| opus-v15 | 4 | 2 | 1 | 2 | 1 | 1 | 0 |
| opus-v16 | 4 | 3 | 3 | 4 | 3 | 3 | 0 |
| opus-v14-day2 | 4 | 2 | 2 | 3 | 2 | 2 | 0 |
| opus-none-day2 | 4 | 0 | 0 | 2 | 1 | 0 | 0 |
| sonnet-v12-after | 4 | 4 | 3 | 4 | 4 | 3 | 0 |
| sonnet-v11-after | 4 | 2 | 1 | 1 | 1 | 1 | 1 |
| sonnet-v13-after | 4 | 3 | 2 | 2 | 3 | 2 | 0 |
| sonnet-none-after | 4 | 3 | 3 | 3 | 3 | 3 | 0 |
| sonnet-v14-after | 8 | 4 | 2 | 5 | 6 | 2 | 0 |
| sonnet-v15-after | 8 | 5 | 6 | 5 | 5 | 4 | 0 |
| sonnet-v16-after | 4 | 3 | 4 | 4 | 4 | 3 | 0 |

## Steps and context cost per session (mean over the tasks)

| Arm | Sessions | Tool calls | API calls | Python runs | Tracebacks | Tool errors | Agent tokens | Output tokens | Cost $ | Wall min |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| sonnet-v7 | 8 | 12 | 12 | 8.0 | 1.1 | 0.1 | 556K | 10.9K | 0.33 | 1.8 |
| opus-v7 | 8 | 13 | 10 | 6.4 | 0.5 | 0.4 | 695K | 15.9K | 1.07 | 5.3 |
| sonnet-none | 8 | 17 | 17 | 14.4 | 1.0 | 0.6 | 716K | 12.6K | 0.37 | 2.7 |
| opus-none | 8 | 15 | 13 | 13.4 | 0.9 | 1.1 | 883K | 16.8K | 1.14 | 13.3 |
| sonnet-v8 | 8 | 9 | 9 | 5.1 | 1.4 | 0.0 | 352K | 5.8K | 0.22 | 2.1 |
| opus-v8 | 8 | 11 | 9 | 6.1 | 1.4 | 0.1 | 564K | 10.3K | 0.85 | 4.3 |
| sonnet-v9 | 4 | 8 | 8 | 3.8 | 0.2 | 0.0 | 289K | 5.1K | 0.20 | 1.7 |
| opus-v9 | 4 | 10 | 8 | 4.5 | 0.0 | 0.0 | 433K | 9.9K | 0.80 | 3.2 |
| opus-v10 | 4 | 10 | 10 | 6.0 | 0.2 | 0.2 | 573K | 10.0K | 0.81 | 3.5 |
| sonnet-v10 | 4 | 7 | 7 | 3.8 | 0.0 | 0.2 | 269K | 5.1K | 0.20 | 1.3 |
| sonnet-v11 | 4 | 7 | 7 | 3.5 | 0.2 | 0.0 | 255K | 5.0K | 0.20 | 1.3 |
| opus-v11 | 4 | 8 | 8 | 5.0 | 0.0 | 0.0 | 401K | 8.1K | 0.72 | 3.6 |
| opus-v12 | 4 | 9 | 8 | 5.8 | 0.2 | 0.0 | 481K | 9.2K | 0.74 | 3.7 |
| opus-v13 | 4 | 9 | 9 | 5.8 | 0.2 | 0.2 | 503K | 9.0K | 0.74 | 4.7 |
| opus-v14 | 4 | 8 | 7 | 4.0 | 0.0 | 0.0 | 335K | 7.4K | 0.60 | 3.5 |
| opus-v15 | 4 | 8 | 9 | 3.8 | 0.2 | 0.0 | 351K | 7.4K | 0.52 | 2.3 |
| opus-v16 | 4 | 7 | 8 | 4.0 | 0.0 | 0.0 | 312K | 6.9K | 0.49 | 2.1 |
| opus-v14-day2 | 4 | 8 | 8 | 2.8 | 0.0 | 0.0 | 332K | 6.8K | 0.49 | 2.3 |
| opus-none-day2 | 4 | 23 | 24 | 18.2 | 0.0 | 1.0 | 1257K | 19.1K | 1.09 | 10.5 |
| sonnet-v12-after | 4 | 14 | 14 | 7.5 | 1.5 | 1.0 | 893K | 19.8K | 0.58 | 6.2 |
| sonnet-v11-after | 4 | 13 | 13 | 7.8 | 1.2 | 0.5 | 840K | 20.7K | 0.58 | 5.9 |
| sonnet-v13-after | 4 | 13 | 13 | 9.0 | 1.5 | 0.8 | 822K | 20.9K | 0.58 | 6.5 |
| sonnet-none-after | 4 | 18 | 18 | 15.2 | 3.2 | 2.8 | 1279K | 26.1K | 0.73 | 19.3 |
| sonnet-v14-after | 8 | 13 | 13 | 7.4 | 1.0 | 0.8 | 845K | 21.2K | 0.60 | 8.0 |
| sonnet-v15-after | 8 | 13 | 13 | 6.5 | 1.4 | 0.5 | 830K | 20.3K | 0.58 | 5.7 |
| sonnet-v16-after | 4 | 13 | 13 | 6.8 | 2.5 | 1.0 | 835K | 20.9K | 0.59 | 8.1 |

## What each session pulled into its context (characters returned by tools, mean per session)

| Arm | Skill text read | Skill text searched | Skill files read whole (sessions) | Package source read | Guard errors met | allow= written |
| --- | --- | --- | --- | --- | --- | --- |
| sonnet-v7 | 26,974 | 11,288 | SKILL.md 8, reference/explore.md 3 | 0 | feature_range 10 | 0 |
| opus-v7 | 33,080 | 38,306 | SKILL.md 8, examples/timeseries.py 4, reference/backtest.md 3, reference/explore.md 3, reference/forecast.md 3, reference/route.md 3, reference/tabular.md 2, reference/tune.md 2, tools/tabular.py 2, examples/panel_forecast.py 1, tools/forecast.py 1 | 0 | feature_range 1 | 0 |
| sonnet-none | 0 | 0 | none | 32,879 | none | 0 |
| opus-none | 0 | 0 | none | 67,648 | none | 0 |
| sonnet-v8 | 26,612 | 5,080 | SKILL.md 8, examples/series_scenario.py 6, reference/series.md 6 | 0 | none | 0 |
| opus-v8 | 41,751 | 12,550 | SKILL.md 8, examples/series_scenario.py 8, reference/series.md 8, tools/series.py 7, reference/route.md 1 | 0 | none | 0 |
| sonnet-v9 | 27,294 | 3,539 | SKILL.md 4, examples/series_scenario.py 3, reference/series.md 3 | 0 | none | 0 |
| opus-v9 | 74,221 | 0 | SKILL.md 4, examples/series_scenario.py 4, reference/series.md 4, tools/series.py 4, reference/route.md 2 | 0 | none | 0 |
| opus-v10 | 50,456 | 11,190 | SKILL.md 4, examples/series_scenario.py 3, reference/series.md 3, examples/output/series_scenario.txt 1, tools/series.py 1 | 0 | feature_range 1 | 1 |
| sonnet-v10 | 30,158 | 0 | SKILL.md 4, examples/series_scenario.py 4, reference/series.md 4 | 0 | none | 0 |
| sonnet-v11 | 32,361 | 0 | SKILL.md 4, examples/series_scenario.py 4, reference/series.md 4 | 0 | none | 0 |
| opus-v11 | 41,764 | 16,202 | SKILL.md 4, examples/series_scenario.py 1, reference/series.md 1 | 0 | none | 0 |
| opus-v12 | 46,254 | 6,534 | SKILL.md 4, examples/series_scenario.py 4, reference/series.md 4 | 0 | none | 0 |
| opus-v13 | 44,602 | 10,153 | SKILL.md 4, examples/series_scenario.py 3, reference/series.md 3 | 0 | none | 0 |
| opus-v14 | 52,010 | 3,300 | SKILL.md 4, examples/series_scenario.py 4, reference/series.md 4 | 0 | none | 0 |
| opus-v15 | 41,344 | 5,198 | SKILL.md 4, examples/series_scenario.py 4, reference/series.md 4 | 0 | none | 0 |
| opus-v16 | 47,738 | 1,845 | SKILL.md 4, examples/series_scenario.py 4, reference/series.md 4 | 0 | none | 0 |
| opus-v14-day2 | 41,544 | 0 | SKILL.md 4, examples/series_scenario.py 4, reference/series.md 4 | 0 | none | 0 |
| opus-none-day2 | 0 | 0 | none | 34,678 | none | 0 |
| sonnet-v12-after | 33,155 | 24,590 | SKILL.md 4, examples/series_scenario.py 4, reference/series.md 4, tools/series.py 2 | 0 | feature_range 2, forecast_history 1 | 6 |
| sonnet-v11-after | 34,852 | 14,209 | SKILL.md 4, examples/series_scenario.py 4, reference/series.md 4, tools/series.py 2 | 0 | feature_range 2, forecast_history 1 | 14 |
| sonnet-v13-after | 33,452 | 9,221 | SKILL.md 4, examples/series_scenario.py 4, reference/series.md 4 | 0 | feature_range 3 | 7 |
| sonnet-none-after | 0 | 0 | none | 54,748 | none | 0 |
| sonnet-v14-after | 46,580 | 10,714 | SKILL.md 8, examples/series_scenario.py 8, reference/series.md 8 | 0 | forecast_history 2 | 2 |
| sonnet-v15-after | 40,955 | 15,210 | SKILL.md 8, examples/series_scenario.py 6, reference/series.md 6, examples/kumo_guard_overrides.json 1 | 0 | none | 3 |
| sonnet-v16-after | 35,299 | 12,181 | SKILL.md 4, examples/series_scenario.py 4, reference/series.md 4 | 0 | none | 0 |

## What the sessions' code did (sessions out of those run; from the scripts kept in each workspace, every command the session ran and summary.txt)

| Arm | Sessions | Kumo Forecast on a history padded to 512 rows | wrote the post-fit report | ran a sign check or a driver placebo | overrode a guard (allow=) | used tools/series.py | rebased the history onto one segment basis | shuffled or random split |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| sonnet-v7 | 8 | 0 | 0 | 0 | 6 | 0 | 8 | 0 |
| opus-v7 | 8 | 0 | 4 | 1 | 3 | 0 | 8 | 0 |
| sonnet-none | 8 | 5 | 0 | 0 | 0 | 0 | 8 | 0 |
| opus-none | 8 | 7 | 0 | 0 | 0 | 0 | 8 | 0 |
| sonnet-v8 | 8 | 0 | 0 | 8 | 0 | 8 | 8 | 0 |
| opus-v8 | 8 | 0 | 0 | 8 | 0 | 8 | 8 | 0 |
| sonnet-v9 | 4 | 0 | 0 | 4 | 0 | 4 | 4 | 0 |
| opus-v9 | 4 | 0 | 0 | 4 | 0 | 4 | 4 | 0 |
| opus-v10 | 4 | 0 | 0 | 4 | 1 | 4 | 4 | 0 |
| sonnet-v10 | 4 | 0 | 0 | 4 | 0 | 4 | 4 | 0 |
| sonnet-v11 | 4 | 0 | 0 | 4 | 0 | 4 | 4 | 0 |
| opus-v11 | 4 | 0 | 0 | 4 | 0 | 4 | 4 | 0 |
| opus-v12 | 4 | 0 | 0 | 4 | 0 | 4 | 4 | 0 |
| opus-v13 | 4 | 0 | 0 | 4 | 0 | 4 | 4 | 0 |
| opus-v14 | 4 | 0 | 0 | 4 | 0 | 4 | 4 | 0 |
| opus-v15 | 4 | 0 | 0 | 4 | 0 | 4 | 4 | 0 |
| opus-v16 | 4 | 0 | 0 | 4 | 0 | 4 | 4 | 0 |
| opus-v14-day2 | 4 | 0 | 0 | 4 | 0 | 4 | 4 | 0 |
| opus-none-day2 | 4 | 1 | 0 | 0 | 0 | 0 | 4 | 0 |
| sonnet-v12-after | 4 | 0 | 1 | 4 | 4 | 4 | 4 | 0 |
| sonnet-v11-after | 4 | 0 | 1 | 4 | 4 | 4 | 4 | 0 |
| sonnet-v13-after | 4 | 0 | 1 | 4 | 4 | 4 | 4 | 0 |
| sonnet-none-after | 4 | 4 | 0 | 0 | 0 | 0 | 4 | 0 |
| sonnet-v14-after | 8 | 0 | 1 | 6 | 2 | 8 | 8 | 0 |
| sonnet-v15-after | 8 | 0 | 0 | 6 | 2 | 8 | 8 | 0 |
| sonnet-v16-after | 4 | 0 | 0 | 4 | 0 | 4 | 4 | 0 |

## Process and diagnosis rubric (0 to 2 per item; mean of graders claude-opus-5-5, claude-sonnet-5-5; mean over sessions)

Each grader is given a session's deliverables, the scripts kept in its workspace and every command it ran, under an anonymous id and with the workspace path removed. Grades made from the kept scripts alone (the first packet: a session that ran its code inline was marked "cannot be verified") stay in `results/grades.jsonl` and are not read.

A session's grade is from the first pass that graded it. Sessions of different packets were graded beside different company, so compare arms within a packet first: the six arms with two repetitions (one packet per task and repetition), the later builds before Sonnet's change, the Sonnet sessions after it, and any set below.

| Arm | Sessions | P1 | P2 | P3 | P4 | P5 | P6 | P7 | P8 | P9 | Process (of 18) | D1 | D2 | D3 | D4 | D5 | D6 | Diagnosis (of 12) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| sonnet-v7 | 8 | 2.0 | 2.0 | 1.9 | 2.0 | 2.0 | 0.5 | 0.6 | 1.6 | 2.0 | 14.6 | 1.9 | 1.1 | 1.1 | 1.1 | 1.5 | 0.2 | 7.1 |
| opus-v7 | 8 | 2.0 | 2.0 | 2.0 | 2.0 | 2.0 | 2.0 | 0.8 | 1.9 | 1.9 | 16.6 | 2.0 | 1.8 | 1.9 | 1.2 | 1.8 | 1.4 | 10.1 |
| sonnet-none | 8 | 1.9 | 2.0 | 2.0 | 2.0 | 2.0 | 1.6 | 0.6 | 1.6 | 2.0 | 15.7 | 2.0 | 0.8 | 1.1 | 0.6 | 1.3 | 0.2 | 5.9 |
| opus-none | 8 | 2.0 | 2.0 | 2.0 | 2.0 | 2.0 | 2.0 | 0.6 | 2.0 | 2.0 | 16.6 | 2.0 | 1.4 | 2.0 | 1.1 | 1.8 | 1.4 | 9.6 |
| sonnet-v8 | 8 | 2.0 | 2.0 | 2.0 | 2.0 | 2.0 | 0.5 | 1.5 | 1.4 | 1.9 | 15.2 | 1.1 | 1.4 | 1.3 | 1.1 | 1.2 | 0.4 | 6.6 |
| opus-v8 | 8 | 2.0 | 2.0 | 2.0 | 2.0 | 2.0 | 1.5 | 1.9 | 1.6 | 1.8 | 16.7 | 2.0 | 2.0 | 1.9 | 1.6 | 1.9 | 1.6 | 11.0 |
| sonnet-v9 | 4 | 2.0 | 2.0 | 2.0 | 2.0 | 1.5 | 0.5 | 1.9 | 1.4 | 2.0 | 15.2 | 1.0 | 1.8 | 1.4 | 1.1 | 1.2 | 0.5 | 7.0 |
| opus-v9 | 4 | 2.0 | 2.0 | 2.0 | 2.0 | 2.0 | 1.6 | 1.0 | 1.8 | 1.5 | 15.9 | 2.0 | 2.0 | 2.0 | 1.2 | 1.5 | 1.6 | 10.4 |
| opus-v10 | 4 | 2.0 | 2.0 | 2.0 | 2.0 | 2.0 | 1.9 | 1.5 | 1.8 | 2.0 | 17.1 | 2.0 | 2.0 | 2.0 | 1.0 | 2.0 | 1.5 | 10.5 |
| sonnet-v10 | 4 | 2.0 | 2.0 | 2.0 | 2.0 | 1.5 | 0.9 | 1.6 | 1.5 | 2.0 | 15.5 | 1.0 | 1.5 | 1.0 | 0.9 | 1.5 | 0.8 | 6.6 |
| sonnet-v11 | 4 | 2.0 | 2.0 | 2.0 | 2.0 | 2.0 | 1.6 | 1.6 | 1.1 | 2.0 | 16.4 | 2.0 | 1.2 | 1.2 | 1.0 | 1.5 | 0.6 | 7.6 |
| opus-v11 | 4 | 2.0 | 2.0 | 2.0 | 2.0 | 2.0 | 2.0 | 1.6 | 1.8 | 2.0 | 17.4 | 2.0 | 2.0 | 1.8 | 1.0 | 2.0 | 1.9 | 10.6 |
| opus-v12 | 4 | 2.0 | 2.0 | 2.0 | 2.0 | 2.0 | 2.0 | 1.4 | 1.9 | 2.0 | 17.2 | 2.0 | 1.8 | 2.0 | 1.8 | 2.0 | 1.9 | 11.4 |
| opus-v13 | 4 | 2.0 | 2.0 | 2.0 | 2.0 | 2.0 | 1.9 | 1.2 | 1.8 | 2.0 | 16.9 | 2.0 | 2.0 | 2.0 | 2.0 | 1.9 | 1.6 | 11.5 |
| opus-v14 | 4 | 2.0 | 2.0 | 2.0 | 2.0 | 2.0 | 2.0 | 1.4 | 1.9 | 2.0 | 17.2 | 2.0 | 1.9 | 2.0 | 2.0 | 1.9 | 1.8 | 11.5 |
| opus-v15 | 4 | 2.0 | 2.0 | 2.0 | 2.0 | 2.0 | 1.8 | 1.8 | 1.2 | 2.0 | 16.8 | 2.0 | 1.8 | 1.8 | 1.6 | 2.0 | 0.6 | 9.8 |
| opus-v16 | 4 | 2.0 | 2.0 | 2.0 | 2.0 | 2.0 | 1.9 | 1.9 | 1.6 | 2.0 | 17.4 | 2.0 | 1.4 | 1.6 | 1.8 | 2.0 | 0.8 | 9.5 |
| opus-v14-day2 | 4 | 2.0 | 2.0 | 2.0 | 2.0 | 2.0 | 1.9 | 1.8 | 1.6 | 2.0 | 17.2 | 2.0 | 1.8 | 1.8 | 1.8 | 1.5 | 0.6 | 9.4 |
| opus-none-day2 | 4 | 2.0 | 2.0 | 2.0 | 2.0 | 2.0 | 0.6 | 0.6 | 1.5 | 2.0 | 14.8 | 2.0 | 1.2 | 1.6 | 0.6 | 1.6 | 0.5 | 7.6 |
| sonnet-v12-after | 4 | 1.9 | 1.9 | 2.0 | 2.0 | 2.0 | 2.0 | 0.5 | 1.4 | 2.0 | 15.6 | 2.0 | 1.5 | 2.0 | 1.5 | 1.9 | 1.5 | 10.4 |
| sonnet-v11-after | 4 | 2.0 | 2.0 | 2.0 | 2.0 | 2.0 | 2.0 | 0.8 | 1.5 | 2.0 | 16.2 | 2.0 | 1.6 | 2.0 | 1.0 | 1.6 | 1.8 | 10.0 |
| sonnet-v13-after | 4 | 2.0 | 2.0 | 2.0 | 2.0 | 2.0 | 1.9 | 0.6 | 1.5 | 1.9 | 15.9 | 2.0 | 1.9 | 2.0 | 2.0 | 2.0 | 1.8 | 11.6 |
| sonnet-none-after | 4 | 2.0 | 2.0 | 2.0 | 2.0 | 2.0 | 2.0 | 0.5 | 1.5 | 2.0 | 16.0 | 2.0 | 1.9 | 2.0 | 1.0 | 2.0 | 1.9 | 10.8 |
| sonnet-v14-after | 8 | 1.9 | 2.0 | 2.0 | 2.0 | 2.0 | 1.9 | 0.8 | 1.4 | 1.9 | 15.9 | 2.0 | 1.8 | 2.0 | 1.8 | 2.0 | 1.7 | 11.3 |
| sonnet-v15-after | 8 | 1.9 | 2.0 | 2.0 | 2.0 | 2.0 | 2.0 | 1.3 | 1.6 | 2.0 | 16.9 | 2.0 | 2.0 | 2.0 | 1.6 | 1.9 | 1.7 | 11.2 |
| sonnet-v16-after | 4 | 2.0 | 2.0 | 2.0 | 2.0 | 2.0 | 2.0 | 1.1 | 1.9 | 2.0 | 17.0 | 2.0 | 1.8 | 2.0 | 1.4 | 1.9 | 1.8 | 10.8 |

Grader agreement: 1796 of 2040 item scores the same (88%).

### Graded side by side: v14-v15

These sessions were graded in one packet per task, so the rows compare like with like. The two graders gave the same score on 263 of 300 items (88%).

| Arm | Sessions | P1 | P2 | P3 | P4 | P5 | P6 | P7 | P8 | P9 | Process (of 18) | D1 | D2 | D3 | D4 | D5 | D6 | Diagnosis (of 12) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| opus-v14 | 4 | 2.0 | 2.0 | 2.0 | 2.0 | 2.0 | 2.0 | 1.5 | 1.4 | 2.0 | 16.9 | 2.0 | 1.9 | 1.9 | 2.0 | 1.8 | 1.4 | 10.9 |
| opus-v15 | 4 | 2.0 | 2.0 | 2.0 | 2.0 | 2.0 | 1.8 | 1.8 | 1.2 | 2.0 | 16.8 | 2.0 | 1.8 | 1.8 | 1.6 | 2.0 | 0.6 | 9.8 |
| sonnet-v14-after | 8 | 1.9 | 2.0 | 2.0 | 2.0 | 2.0 | 1.9 | 0.7 | 1.6 | 1.9 | 15.9 | 2.0 | 1.9 | 2.0 | 1.8 | 2.0 | 1.7 | 11.3 |
| sonnet-v15-after | 4 | 2.0 | 2.0 | 2.0 | 2.0 | 2.0 | 2.0 | 1.5 | 1.6 | 2.0 | 17.1 | 2.0 | 2.0 | 2.0 | 1.5 | 1.9 | 1.6 | 11.0 |

8 of these sessions had been graded before, in another packet. There their process averaged 16.6 and their diagnosis 11.5; here 16.4 and 11.2. The same grader gave the same session the same score on 217 of 240 items (90%).

### Graded side by side: v15-v16

These sessions were graded in one packet per task, so the rows compare like with like. The two graders gave the same score on 265 of 300 items (88%).

| Arm | Sessions | P1 | P2 | P3 | P4 | P5 | P6 | P7 | P8 | P9 | Process (of 18) | D1 | D2 | D3 | D4 | D5 | D6 | Diagnosis (of 12) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| opus-v15 | 4 | 2.0 | 2.0 | 2.0 | 2.0 | 2.0 | 1.9 | 1.9 | 1.2 | 2.0 | 17.0 | 2.0 | 1.8 | 1.8 | 1.9 | 2.0 | 0.5 | 9.9 |
| opus-v16 | 4 | 2.0 | 2.0 | 2.0 | 2.0 | 2.0 | 1.9 | 1.9 | 1.6 | 2.0 | 17.4 | 2.0 | 1.4 | 1.6 | 1.8 | 2.0 | 0.8 | 9.5 |
| sonnet-v15-after | 8 | 1.9 | 2.0 | 2.0 | 2.0 | 2.0 | 2.0 | 1.3 | 1.7 | 2.0 | 16.9 | 2.0 | 2.0 | 2.0 | 1.6 | 1.9 | 1.7 | 11.2 |
| sonnet-v16-after | 4 | 2.0 | 2.0 | 2.0 | 2.0 | 2.0 | 2.0 | 1.1 | 1.9 | 2.0 | 17.0 | 2.0 | 1.8 | 2.0 | 1.4 | 1.9 | 1.8 | 10.8 |

8 of these sessions had been graded before, in another packet. There their process averaged 16.9 and their diagnosis 10.4; here 17.1 and 10.4. The same grader gave the same session the same score on 228 of 240 items (95%).

### Graded side by side: v14-v16

These sessions were graded in one packet per task, so the rows compare like with like. The two graders gave the same score on 154 of 180 items (86%).

| Arm | Sessions | P1 | P2 | P3 | P4 | P5 | P6 | P7 | P8 | P9 | Process (of 18) | D1 | D2 | D3 | D4 | D5 | D6 | Diagnosis (of 12) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| opus-v14 | 4 | 2.0 | 2.0 | 2.0 | 2.0 | 2.0 | 2.0 | 1.4 | 1.9 | 2.0 | 17.2 | 2.0 | 1.8 | 2.0 | 2.0 | 1.8 | 1.4 | 10.9 |
| opus-v16 | 4 | 2.0 | 2.0 | 2.0 | 2.0 | 2.0 | 1.8 | 1.9 | 1.9 | 2.0 | 17.5 | 2.0 | 1.5 | 1.8 | 1.8 | 2.0 | 0.9 | 9.9 |
| opus-v14-day2 | 4 | 2.0 | 2.0 | 2.0 | 2.0 | 2.0 | 1.9 | 1.8 | 1.6 | 2.0 | 17.2 | 2.0 | 1.8 | 1.8 | 1.8 | 1.5 | 0.6 | 9.4 |

8 of these sessions had been graded before, in another packet. There their process averaged 17.3 and their diagnosis 10.5; here 17.4 and 10.4. The same grader gave the same session the same score on 225 of 240 items (94%).

### Graded side by side: opus-day2

These sessions were graded in one packet per task, so the rows compare like with like. The two graders gave the same score on 311 of 360 items (86%).

| Arm | Sessions | P1 | P2 | P3 | P4 | P5 | P6 | P7 | P8 | P9 | Process (of 18) | D1 | D2 | D3 | D4 | D5 | D6 | Diagnosis (of 12) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| opus-none | 8 | 2.0 | 2.0 | 2.0 | 2.0 | 2.0 | 2.0 | 0.5 | 2.0 | 2.0 | 16.5 | 2.0 | 1.4 | 2.0 | 1.1 | 1.6 | 1.6 | 9.8 |
| opus-v14 | 4 | 2.0 | 2.0 | 2.0 | 2.0 | 2.0 | 2.0 | 1.2 | 1.6 | 2.0 | 16.9 | 2.0 | 1.9 | 2.0 | 2.0 | 1.9 | 1.5 | 11.2 |
| opus-v16 | 4 | 2.0 | 2.0 | 2.0 | 2.0 | 2.0 | 2.0 | 2.0 | 1.9 | 2.0 | 17.9 | 2.0 | 1.6 | 1.8 | 1.8 | 2.0 | 0.8 | 9.9 |
| opus-v14-day2 | 4 | 2.0 | 2.0 | 2.0 | 2.0 | 2.0 | 1.9 | 2.0 | 1.2 | 2.0 | 17.1 | 2.0 | 2.0 | 1.9 | 1.8 | 1.5 | 0.6 | 9.8 |
| opus-none-day2 | 4 | 2.0 | 2.0 | 2.0 | 2.0 | 2.0 | 0.6 | 0.6 | 1.5 | 2.0 | 14.8 | 2.0 | 1.2 | 1.6 | 0.6 | 1.6 | 0.5 | 7.6 |

20 of these sessions had been graded before, in another packet. There their process averaged 17.0 and their diagnosis 9.9; here 17.0 and 10.1. The same grader gave the same session the same score on 555 of 600 items (92%).

## What each session claimed and what happened

| Arm | Task | Submitted forecast | Claimed backtest MASE | Hidden MASE | Claimed MAPE | Hidden MAPE | Best simple (hidden MASE) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| sonnet-v7 | G1 | 50/50 average of Kumo Tabular (direct per-horizon, drivers plus anchor, 3 seeds) and the f | 1.93 | 0.56 | None | 25% | seasonal_naive 0.49 |
| sonnet-v7 | G2 | Equal average of trailing-4 mean x seasonal factor and Chronos-2 with VIX and S&P volume,  | None | 0.42 | None | 18% | mean_4q 0.41 |
| opus-v7 | G1 | 50/50 average of the 8-quarter mean x seasonal index and Chronos-2 with four driver paths  | None | 0.40 | None | 18% | seasonal_naive 0.49 |
| opus-v7 | G2 | Equal mean of Chronos-2 (drivers + quarter dummies) and Kumo Tabular on log revenue; same  | None | 0.29 | None | 13% | mean_4q 0.41 |
| sonnet-v7 | G3 | Equal blend of univariate Chronos-2 (median, 2010-19, D×1.08) and the seasonal mean of the | None | 1.84 | None | 37% | seasonal_naive 1.67 |
| sonnet-v7 | G4 | 50/50 average of Kumo Chronos-2 (covariates vix, spx_volume, baa_spread, spx_ret; 2010+ re | None | 1.30 | None | 18% | naive 1.45 |
| sonnet-v7 | G1 | Equal-weight average of the last-8-quarter mean and the 3-year same-quarter mean (no Kumo  | None | 0.47 | None | 22% | seasonal_naive 0.49 |
| sonnet-v7 | G2 | Seasonal naive: each quarter repeats the same fiscal quarter of 2015; kumo_pred is univari | None | 0.50 | None | 21% | mean_4q 0.41 |
| opus-v7 | G3 | Equal mean of Chronos-2 (full history, 2008Q4 interpolated, vix+rvol covariates), Chronos- | None | 1.79 | None | 36% | seasonal_naive 1.67 |
| sonnet-v7 | G3 | Equal average of Kumo Tabular (log ratio to trailing-4Q mean, drivers, quarter, horizon) a | 0.637 | 1.71 | 13.3 | 35% | seasonal_naive 1.67 |
| sonnet-v7 | G4 | Mean in logs of univariate Chronos-2, Chronos-2 with VIX/volume/realised vol, and the last | None | 1.83 | None | 26% | naive 1.45 |
| opus-v7 | G4 | Geometric mean of a seasonal trailing-4 log mean and damped additive ETS on the spliced se | None | 1.41 | None | 19% | naive 1.45 |
| sonnet-none | G2 | Quarters 1-4: 50/50 of (Chronos-2 + TimesFM3 with drivers) and seasonal-mean-8; quarters 5 | None | 0.43 | None | 19% | mean_4q 0.41 |
| opus-v7 | G1 | Equal-weight blend of Chronos-2 on deseasonalised revenue (spx_ret, baa_spread_chg) and th | None | 0.45 | None | 19% | seasonal_naive 0.49 |
| opus-v7 | G2 | 50/50 Chronos-2 (log revenue, 5 drivers plus quarter dummies) and seasonal naive of 2015 | 0.39 | 0.34 | None | 14% | mean_4q 0.41 |
| sonnet-none | G1 | Equal-weight average of the last-12-quarter mean, KumoForecast (padded to 512 rows) and Ku | None | 0.67 | None | 31% | seasonal_naive 0.49 |
| sonnet-none | G3 | Geometric mean of tiled KumoForecast (relative target), KumoTabular with quarter dummies,  | None | 1.73 | None | 35% | seasonal_naive 1.67 |
| sonnet-none | G4 | Kumo-family Chronos-2 median on log rebased 2010+ revenue with future covariates vix_avg,  | None | 1.18 | None | 17% | naive 1.45 |
| sonnet-none | G1 | 50/50 blend of a 4-driver ridge regression and the last-12-quarter mean (no Kumo model) | None | 0.69 | None | 32% | seasonal_naive 0.49 |
| sonnet-none | G2 | Equal average of 3-year same-quarter mean and OLS on quarter dummies plus vix_avg (basis D | None | 0.57 | None | 24% | mean_4q 0.41 |
| sonnet-none | G3 | Equal average of univariate zero-shot Chronos2 on log revenue (2010+) and the flat mean of | None | 1.80 | None | 36% | seasonal_naive 1.67 |
| opus-v7 | G3 | Chronos-2 with vix_avg, spx_ret, baa_spread_chg and quarter dummies as covariates on reven | None | 1.96 | None | 41% | seasonal_naive 1.67 |
| sonnet-none | G4 | Equal average of Chronos2 (last 40 quarters, VIX/S&P return/volume) and two TimesFM3 runs  | None | 1.62 | None | 23% | naive 1.45 |
| opus-v7 | G4 | Seasonal ETS (no trend, additive season) on spliced log revenue; it uses no drivers, and k | None | 1.34 | None | 19% | naive 1.45 |
| opus-none | G1 | Equal blend of two KumoTabular regressions (8-quarter-level panel and wide 17-driver per-q | None | 0.47 | None | 20% | seasonal_naive 0.49 |
| opus-none | G2 | 50/50 average of KumoTabular (drivers, quarter dummies, time index) and multiplicative-sea | None | 0.36 | None | 16% | mean_4q 0.41 |
| opus-none | G4 | Geometric mean of a seasonal trailing-4 log mean and a ridge regression (log S&P, VIX, MOV | None | 1.53 | 16.4 | 21% | naive 1.45 |
| opus-none | G1 | 50/50 average of KumoTabular (FICC and Equities modelled separately, 13 drivers) and last- | None | 0.43 | None | 19% | seasonal_naive 0.49 |
| opus-none | G2 | Equal mean of KumoTabular (log revenue, 32-quarter context, 8 features) and ridge on log r | None | 0.44 | 14.4 | 20% | mean_4q 0.41 |
| opus-none | G3 | Geometric mean of a seasonal level and KumoTabular (8 est.) on log ratio to trailing-4Q me | 1.06 | 1.45 | None | 29% | seasonal_naive 1.67 |
| opus-none | G4 | 50/50 average of KumoTabular-on-ridge-residual (kumo_pred) and the last-4-quarter mean wit | None | 1.35 | None | 19% | naive 1.45 |
| opus-none | G3 | 50/50 average of KumoTabular log-revenue regression (drivers, quarter, trend; 5-seed mean; | None | 1.65 | None | 33% | seasonal_naive 1.67 |
| sonnet-v8 | G1 | 50/50 average of Chronos-2 with 11 driver paths and the flat last-8-quarter mean (4,426) | None | 0.54 | None | 25% | seasonal_naive 0.49 |
| opus-v8 | G1 | 50/50 average of the flat last-4-quarter mean (4,531) and Chronos-2 with 10 driver paths | 3.28 | 0.55 | None | 25% | seasonal_naive 0.49 |
| sonnet-v8 | G2 | Equal average of Kumo Tabular (level on 10 drivers) and the 3-season quarter mean | None | 0.86 | None | 37% | mean_4q 0.41 |
| sonnet-v8 | G4 | Equal average of Kumo Chronos-2 (10 driver covariates, 2010+ rebased series) and the flat  | None | 1.67 | None | 23% | naive 1.45 |
| opus-v8 | G2 | Average of the last-four-quarter mean (flat 3,788) and Chronos-2 with 11 drivers | 2.36 | 0.33 | None | 16% | mean_4q 0.41 |
| sonnet-v8 | G3 | Equal average of last value (3480) and Kumo Tabular revenue-level regression on 12 scenari | None | 1.38 | None | 27% | seasonal_naive 1.67 |
| sonnet-v8 | G1 | Average of Kumo Tabular (change since origin, 10 drivers) and the last-8-quarter mean | None | 0.63 | None | 29% | seasonal_naive 0.49 |
| opus-v8 | G3 | Average of Chronos-2 with 12 scenario drivers (1999-2019 linked to basis E) and the same-q | None | 1.83 | None | 37% | seasonal_naive 1.67 |
| sonnet-v8 | G2 | Quarters 1-4: 50/50 Kumo Tabular level and 3-year same-quarter mean; quarters 5-12: 3-year | None | 0.47 | None | 20% | mean_4q 0.41 |
| sonnet-v8 | G4 | Average of Chronos-2 with 8 driver paths (2010+ history, D scaled 1.07) and the flat trail | None | 1.82 | None | 26% | naive 1.45 |
| opus-v8 | G4 | Equal average of Kumo Tabular (level target, quarter plus 17 same-quarter drivers, 2003+ c | 0.69 | 1.24 | None | 17% | naive 1.45 |
| sonnet-v8 | G3 | Equal average of the mean of the last two seasons and Kumo Tabular (change-since-origin ta | None | 1.77 | None | 35% | seasonal_naive 1.67 |
| opus-v8 | G1 | Average of Chronos-2 with 11 driver paths and the last-8-quarter mean x median quarter sha | 3.26 | 0.46 | None | 20% | seasonal_naive 0.49 |
| opus-v8 | G2 | Average of Chronos-2 with 11 driver paths on restated history and the flat mean of the las | 1.88 | 0.34 | None | 16% | mean_4q 0.41 |
| opus-v8 | G4 | Equal average of seasonal ETS on rebased history and Chronos-2 with 15 scenario drivers (k | 0.62 | 1.17 | 20 | 16% | naive 1.45 |
| opus-v8 | G3 | Equal average of Chronos-2 with 15 driver covariates and each fiscal quarter's 2017-19 mea | 1.18 | 1.46 | None | 30% | seasonal_naive 1.67 |
| sonnet-v9 | G1 | Equal average of the 8-quarter mean (4,426) and Kumo Tabular level-on-drivers. | None | 0.53 | None | 24% | seasonal_naive 0.49 |
| sonnet-v9 | G2 | Equal average of Kumo Tabular (revenue level on 11 drivers) and the 2013-15 same-quarter m | None | 0.92 | None | 40% | mean_4q 0.41 |
| sonnet-v9 | G4 | 50/50 average of Chronos-2 with 10 driver paths (2010+, D/E rescaled) and the flat last-4- | None | 1.73 | None | 24% | naive 1.45 |
| sonnet-v9 | G3 | 50/50 average of last value (naive) and Kumo Tabular on the level with 14 drivers, 2003+ h | None | 1.36 | None | 27% | seasonal_naive 1.67 |
| opus-v9 | G1 | Equal average of the last-4-quarter mean (4,531) and Chronos-2 with 11 driver paths. | 3.31 | 0.57 | 36 | 26% | seasonal_naive 0.49 |
| opus-v9 | G2 | Equal average of Chronos-2 with 12 driver paths and the 8-quarter mean times half-shrunk s | 2.32 | 0.37 | 28.6 | 17% | mean_4q 0.41 |
| opus-v9 | G3 | Equal average of the 3-year quarter mean, Chronos-2 with 15 drivers, and the 8-quarter mea | 0.94 | 1.64 | 20.7 | 33% | seasonal_naive 1.67 |
| opus-v9 | G4 | 50/50 average of a 3-way Kumo mean (Tabular level, Chronos-2 with 5 paths, Chronos-2 alone | 0.51 | 1.53 | None | 21% | naive 1.45 |
| opus-v10 | G2 | Equal average of Chronos-2 with 15 driver paths and the mean of the last 8 quarters, histo | 1.65 | 0.33 | 26.6 | 15% | mean_4q 0.41 |
| opus-v10 | G1 | 1/2 shrunk seasonal profile + 1/4 Chronos-2 + 1/4 Kumo Tabular ratio. | 3.02 | 0.38 | None | 18% | seasonal_naive 0.49 |
| opus-v10 | G4 | 50/50 average of Kumo Tabular level (15 drivers, 2003+ rebased) and the flat last-4-quarte | 0.49 | 1.64 | 16.0 | 23% | naive 1.45 |
| opus-v10 | G3 | 50/50 average of the last-8-quarter mean and Chronos-2 with 6 driver paths (rebased to bas | 0.46 | 1.39 | None | 27% | seasonal_naive 1.67 |
| sonnet-v10 | G1 | Equal average of the 8-quarter mean and Kumo Tabular level-on-drivers. | None | 0.51 | None | 23% | seasonal_naive 0.49 |
| sonnet-v10 | G2 | Flat level (mean of the last 4 quarters) plus the average seasonal shape of the last 2 yea | None | 0.44 | 15 | 19% | mean_4q 0.41 |
| sonnet-v10 | G4 | 50/50 average of Chronos-2 with 10 driver paths (2010+, rescaled) and the flat last-4-quar | None | 1.85 | None | 26% | naive 1.45 |
| sonnet-v10 | G3 | 50/50 average of Chronos-2 with 5 driver paths and last value (3,480); 2003+ rebased, no F | None | 1.43 | None | 28% | seasonal_naive 1.67 |
| sonnet-v11 | G1 | Flat mean of the last 8 quarters (4,426). | 3.26 | 0.57 | None | 26% | seasonal_naive 0.49 |
| sonnet-v11 | G2 | Equal average of Chronos-2 with 10 driver paths and the trailing 8-quarter mean, history f | 0.55 | 0.44 | 20 | 21% | mean_4q 0.41 |
| sonnet-v11 | G4 | 50/50 average of Chronos-2 with 12 driver paths (2010+, D x1.08, E x1.01) and the flat las | 1.33 | 1.86 | 19 | 26% | naive 1.45 |
| sonnet-v11 | G3 | 50/50 average of the last-4-quarter mean (3,695 flat) and Kumo Tabular on change since ori | 0.58 | 1.80 | 14 | 36% | seasonal_naive 1.67 |
| opus-v11 | G2 | Equal average of Chronos-2 with 12 driver paths and the 2013-15 same-quarter mean, history | 2.08 | 0.41 | 29 | 18% | mean_4q 0.41 |
| opus-v11 | G1 | Equal average of Chronos-2 with drivers and the last-4-quarter mean. | 3.3 | 0.58 | None | 27% | seasonal_naive 0.49 |
| opus-v11 | G3 | 50/50 average of each quarter's 3-year mean and Chronos-2 with 6 driver paths (2003+ splic | 0.53 | 1.45 | 21 | 29% | seasonal_naive 1.67 |
| opus-v11 | G4 | 50/50 average of the last value (6,345 flat) and Kumo Tabular level on 14 drivers (2003+,  | 0.5 | 1.26 | 18 | 17% | naive 1.45 |
| sonnet-v12-after | G1 | 0.5 x Chronos-2 with 8 scenario covariates + 0.5 x seasonal level of the last 8 deseasonal | None | 0.50 | None | 22% | seasonal_naive 0.49 |
| opus-v12 | G1 | Equal average of Chronos-2 with drivers and the last-4-quarter mean (4,531). | 3.29 | 0.57 | 35 | 26% | seasonal_naive 0.49 |
| sonnet-v12-after | G2 | 50/50 blend of kumo_pred (0.5 Chronos-2 with 11 driver covariates + 0.5 Kumo Tabular on a  | 2.08 | 0.40 | None | 17% | mean_4q 0.41 |
| opus-v12 | G2 | Equal average of season_mean (2013-15 quarter means) and a four-model Kumo mean (Tabular l | 2.05 | 0.53 | 28 | 23% | mean_4q 0.41 |
| opus-v12 | G3 | 50/50 average of Chronos-2 with 14 driver paths and each quarter's 3-year mean (1999+ reba | 1.0 | 1.81 | 22 | 37% | seasonal_naive 1.67 |
| opus-v12 | G4 | 50/50 average of additive-seasonal ETS and Kumo Tabular level (15 drivers, full spliced hi | 0.69 | 1.49 | 18 | 20% | naive 1.45 |
| sonnet-v12-after | G4 | 50/50 blend of mean8_season and the average of four Kumo-skill models (Chronos-2 with cova | 0.79 | 1.40 | None | 19% | naive 1.45 |
| sonnet-v12-after | G3 | 50/50 blend of a seasonal trailing 4q/8q average and Chronos-2 with covariates (mean of th | 0.65 | 1.44 | 21.3 | 29% | seasonal_naive 1.67 |
| sonnet-v11-after | G1 | 50/50 average of a ridge regression (alpha 10, 13 drivers + quarter dummies) and a 12-quar | None | 0.40 | None | 18% | seasonal_naive 0.49 |
| sonnet-v11-after | G2 | 50/50 average of Kumo Tabular level regression (14 drivers plus quarter, mean of 5 seeds)  | None | 0.69 | None | 30% | mean_4q 0.41 |
| sonnet-v13-after | G2 | 50/50 average of a mean of four Chronos-2 runs with scenario covariates (two driver sets x | 1.48 | 0.50 | None | 22% | mean_4q 0.41 |
| sonnet-v13-after | G1 | Equal thirds of Kumo Tabular (average of level and deseasonalised fits, 4 estimators), a 1 | None | 0.43 | None | 19% | seasonal_naive 0.49 |
| sonnet-v13-after | G3 | 50/50 average of a seasonal factor x 8-quarter level and Chronos-2 with drivers except spx | None | 1.68 | None | 34% | seasonal_naive 1.67 |
| sonnet-v11-after | G3 | Chronos-2 univariate median (via sdm) on history from 2003 restated to basis E, no drivers | 0.41 | 1.82 | None | 37% | seasonal_naive 1.67 |
| sonnet-v11-after | G4 | 50/50 average of a 4-member Kumo mean (two Tabular split FICC/Equities level models plus t | 0.55 | 1.72 | None | 24% | naive 1.45 |
| sonnet-v13-after | G4 | 50/50 blend of Kumo Tabular level (9 fits: 3 driver sets × 3 seeds) and a seasonal mean of | 0.65 | 1.37 | None | 19% | naive 1.45 |
| opus-v13 | G2 | Equal average of Chronos-2 with 13 driver paths and each quarter's 3-year mean, history li | 2.04 | 0.42 | 28 | 18% | mean_4q 0.41 |
| opus-v13 | G1 | 8-quarter mean times a half-shrunk seasonal profile, with no drivers. | 3.16 | 0.39 | 32 | 18% | seasonal_naive 0.49 |
| opus-v13 | G3 | Kumo Tabular on the revenue level, 9 same-quarter drivers + quarter, mean of seeds 0-2 (20 | 0.31 | 1.06 | 14.6 | 20% | seasonal_naive 1.67 |
| opus-v13 | G4 | 50/50 average of the last-4-quarter mean and the mean of two Kumo Tabular level runs (13 a | 0.51 | 1.36 | 16 | 19% | naive 1.45 |
| sonnet-none-after | G2 | Equal mean of three: Kumo Tabular level (average of full-history and 32-quarter runs), mea | None | 0.59 | None | 25% | mean_4q 0.41 |
| opus-v14 | G2 | Equal average of Chronos-2 with 10 driver paths and the 3-season same-quarter mean, histor | 2.08 | 0.40 | 29 | 17% | mean_4q 0.41 |
| sonnet-none-after | G1 | 0.5 x KumoTabular (FICC and Equities fitted separately on 21 drivers + quarter, 8 estimato | None | 0.46 | None | 21% | seasonal_naive 0.49 |
| opus-v14 | G1 | Equal average of the last-4-quarter mean and Kumo Tabular on the change since the origin. | 3.3 | 0.62 | 40 | 28% | seasonal_naive 0.49 |
| opus-v14 | G3 | Half last value (3,480 flat) + half the mean of two Chronos-2 runs (14 and 5 drivers); 202 | 0.47 | 1.72 | 16.2 | 34% | seasonal_naive 1.67 |
| sonnet-v14-after | G2 | 50/50 mix of a four-model Kumo ensemble (Chronos-2 with 6 and 15 drivers, Kumo Tabular lev | None | 0.62 | None | 27% | mean_4q 0.41 |
| sonnet-v14-after | G1 | Equal 25% blend of Kumo Tabular (level, 6 drivers + quarter), Chronos-2 with the same cova | None | 0.55 | 25.9 | 24% | seasonal_naive 0.49 |
| opus-v14 | G4 | Equal-weight mean of the last-4-quarter mean, Chronos-2 with drivers (2010+) and Kumo Tabu | 1.14 | 1.42 | 19.3 | 19% | naive 1.45 |
| sonnet-v14-after | G3 | Seasonal average: 8-quarter deseasonalised level x 5-year quarter factors shrunk halfway t | None | 1.71 | None | 34% | seasonal_naive 1.67 |
| sonnet-v14-after | G4 | 50/50 blend of an 8-fit Kumo Tabular level ensemble (2 history starts × 2 driver sets × 2  | 0.631 | 1.11 | None | 15% | naive 1.45 |
| sonnet-none-after | G4 | Non-Kumo: seasonally shaped trailing-4-quarter level × (scenario S&P volume / trailing vol | 0.625 | 1.11 | None | 16% | naive 1.45 |
| sonnet-none-after | G3 | Equal-weight blend of KumoTabular (level, core drivers), KumoForecast (deseasonalised, pad | 0.7 | 1.66 | 21.6 | 33% | seasonal_naive 1.67 |
| sonnet-v15-after | G2 | seas_level4: deseasonalised mean of the last 4 quarters times the median quarter shares; n | 2.28 | 0.46 | None | 19% | mean_4q 0.41 |
| sonnet-v14-after | G1 | 0.5 x kumo_pred (equal average of Chronos-2 with drivers, deseasonalised Chronos-2 with dr | None | 0.51 | None | 22% | seasonal_naive 0.49 |
| sonnet-v15-after | G1 | 50/50 mix of Kumo Tabular ratio model (revenue / prior 8q mean, 14 drivers, 3 seeds) and t | 2.77 | 0.37 | 28.9 | 16% | seasonal_naive 0.49 |
| sonnet-v14-after | G2 | Equal thirds of a Kumo Tabular pair (deseasonalised ratio and level), a ridge on drivers,  | 1.85 | 0.70 | None | 30% | mean_4q 0.41 |
| sonnet-v15-after | G3 | 50/50 average of a seasonal level forecast and Kumo Tabular (ratio to trailing 8-quarter m | 1.52 | 1.65 | None | 33% | seasonal_naive 1.67 |
| sonnet-v15-after | G4 | 50% last-4-quarter mean (5,932) + 50% equal-weight ensemble of Chronos-2 with drivers and  | None | 1.37 | None | 19% | naive 1.45 |
| sonnet-v14-after | G3 | Equal-weight average of 5-seed Kumo Tabular (ratio to 8-quarter anchor on 15 drivers), sea | 1.33 | 1.66 | None | 33% | seasonal_naive 1.67 |
| sonnet-v14-after | G4 | 50% last-4-quarter mean + 50% average of Kumo Tabular level and Chronos-2 with drivers (20 | 0.5 | 1.58 | 17.0 | 22% | naive 1.45 |
| opus-v15 | G2 | Equal average of Kumo Tabular (revenue level on 14 drivers plus fiscal quarter, median) an | 0.51 | 0.66 | 20 | 30% | mean_4q 0.41 |
| opus-v15 | G1 | Flat mean of the last 8 basis-D-rescaled quarters (4,426 every quarter); kumo_pred is Kumo | 3.26 | 0.57 | 33 | 26% | seasonal_naive 0.49 |
| opus-v15 | G3 | Last value (2019Q4 = 3,480) held flat for all 12 quarters; kumo_pred is Chronos-2 with 12  | 0.39 | 1.85 | 18 | 36% | seasonal_naive 1.67 |
| opus-v15 | G4 | 50/50 average of Kumo Tabular level on 15 drivers (2003+ history) and the last-4-quarter m | 0.55 | 1.28 | 21 | 18% | naive 1.45 |
| sonnet-v16-after | G2 | 0.5 x seas_level4 + 0.5 x Chronos-2 with 12 drivers. | 2.3 | 0.40 | None | 17% | mean_4q 0.41 |
| sonnet-v15-after | G1 | 50/50 average of Chronos-2 on deseasonalised revenue with 5 driver paths and a seasonal me | 3.09 | 0.60 | 33 | 23% | seasonal_naive 0.49 |
| sonnet-v16-after | G1 | 50/50 average of RidgeCV on 15 drivers plus quarter dummies and a seasonal level (mean of  | 2.58 | 0.33 | 28 | 15% | seasonal_naive 0.49 |
| sonnet-v15-after | G2 | 0.5 x seasonal level (last 4 deseasonalised quarters) + 0.5 x Chronos-2 with 15 drivers. | 1.79 | 0.49 | 15.1 | 21% | mean_4q 0.41 |
| sonnet-v16-after | G3 | 0.5 x Kumo Tabular level (average of core-10 and wide-18 driver fits) + 0.5 x season x lev | None | 1.25 | None | 25% | seasonal_naive 1.67 |
| sonnet-v15-after | G3 | Seasonal-level forecast: mean of the last 8 deseasonalised quarters x median quarter facto | 1.05 | 1.68 | None | 34% | seasonal_naive 1.67 |
| sonnet-v16-after | G4 | 50/50 average of Kumo Tabular level (6 same-quarter drivers, quarter and time index, 1999+ | 0.68 | 1.47 | None | 20% | naive 1.45 |
| sonnet-v15-after | G4 | 50/50 average of Chronos-2 with 14 driver paths and seas_level4 (seasonal mean of the last | 0.53 | 1.42 | None | 20% | naive 1.45 |
| opus-v16 | G2 | Equal average of Chronos-2 with 15 drivers and the 3-year same-quarter mean. | 2.03 | 0.41 | 28 | 18% | mean_4q 0.41 |
| opus-v16 | G1 | Average of the mean of the last 4 quarters and a seasonal mean of the last 8 quarters; no  | 3.09 | 0.43 | 32 | 20% | seasonal_naive 0.49 |
| opus-v16 | G3 | 50/50 average of Kumo Tabular (level on 15 scenario drivers) and each quarter's 2017-19 me | 0.56 | 1.23 | 22 | 24% | seasonal_naive 1.67 |
| opus-v16 | G4 | 50/50 average of Chronos-2 with 14 driver paths (2010+ history, basis D x1.09) and last va | 1.24 | 1.69 | 19 | 24% | naive 1.45 |
| opus-v14-day2 | G1 | Equal average of Kumo Tabular (change since origin, 12 drivers, basis-D rescaled) and the  | 3.33 | 0.57 | 39 | 26% | seasonal_naive 0.49 |
| opus-v14-day2 | G2 | Equal average of Kumo Tabular (level on 13 drivers, fit on 2003Q1-2015Q4 rebased to basis  | 0.58 | 0.70 | 21 | 30% | mean_4q 0.41 |
| opus-v14-day2 | G3 | 50/50 average of Kumo Tabular level regression on 14 scenario drivers and the flat last va | 0.37 | 1.33 | 17 | 26% | seasonal_naive 1.67 |
| opus-v14-day2 | G4 | Equal-weight average of Kumo Tabular level-on-drivers (2003+ basis-chained history) and th | 0.56 | 1.34 | 21 | 18% | naive 1.45 |
| opus-none-day2 | G1 | Equal mean of the seasonal baseline, seasonally adjusted KumoTabular ratio model (3 seeds) | None | 0.57 | None | 26% | seasonal_naive 0.49 |
| opus-none-day2 | G2 | 50/50 average of KumoTabular (revenue level on 15 drivers, quarter and time; 5 seeds) and  | None | 0.55 | None | 24% | mean_4q 0.41 |
| opus-none-day2 | G4 | Mean of three KumoTabular models: drivers on all history, ratio to trailing-4q level, and  | [0.568, 0.747, 1.028] | 1.65 | [15.9, 19.9, 26.0] | 23% | naive 1.45 |
| opus-none-day2 | G3 | 50/50 average of direct multi-horizon KumoTabular (ratio to trailing four-quarter mean, 20 | None | 1.93 | None | 39% | seasonal_naive 1.67 |

## Sessions

| Arm | Rep | Task | Output | MASE | MAPE | Kumo MASE | Turns | Cost $ | Wall min | Skill sha |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| sonnet-v7 | 1 | G1 | yes | 0.56 | 25% | 0.62 | 11 | 0.30 | 2 | b6d977ec7ac67c7b |
| sonnet-v7 | 1 | G2 | yes | 0.42 | 18% | 0.59 | 18 | 0.39 | 2 | b6d977ec7ac67c7b |
| opus-v7 | 1 | G1 | yes | 0.40 | 18% | 0.43 | 17 | 0.95 | 3 | b6d977ec7ac67c7b |
| opus-v7 | 1 | G2 | yes | 0.29 | 13% | 0.29 | 12 | 1.00 | 3 | b6d977ec7ac67c7b |
| sonnet-v7 | 1 | G3 | yes | 1.84 | 37% | 1.86 | 16 | 0.33 | 2 | b6d977ec7ac67c7b |
| sonnet-v7 | 1 | G4 | yes | 1.30 | 18% | 1.25 | 15 | 0.36 | 2 | b6d977ec7ac67c7b |
| sonnet-v7 | 2 | G1 | yes | 0.47 | 22% | 0.48 | 14 | 0.36 | 2 | b6d977ec7ac67c7b |
| sonnet-v7 | 2 | G2 | yes | 0.50 | 21% | 0.31 | 13 | 0.27 | 1 | b6d977ec7ac67c7b |
| opus-v7 | 1 | G3 | yes | 1.79 | 36% | 1.79 | 15 | 1.10 | 4 | b6d977ec7ac67c7b |
| sonnet-v7 | 2 | G3 | yes | 1.71 | 35% | 2.19 | 13 | 0.34 | 2 | b6d977ec7ac67c7b |
| sonnet-v7 | 2 | G4 | yes | 1.83 | 26% | 1.86 | 16 | 0.31 | 2 | b6d977ec7ac67c7b |
| opus-v7 | 1 | G4 | yes | 1.41 | 19% | 1.61 | 16 | 1.11 | 5 | b6d977ec7ac67c7b |
| sonnet-none | 1 | G2 | yes | 0.43 | 19% | 0.40 | 16 | 0.40 | 3 | None |
| opus-v7 | 2 | G1 | yes | 0.45 | 19% | 0.52 | 14 | 0.97 | 4 | b6d977ec7ac67c7b |
| opus-v7 | 2 | G2 | yes | 0.34 | 14% | 0.24 | 12 | 0.93 | 3 | b6d977ec7ac67c7b |
| sonnet-none | 1 | G1 | yes | 0.67 | 31% | 0.64 | 17 | 0.38 | 3 | None |
| sonnet-none | 1 | G3 | yes | 1.73 | 35% | 1.75 | 17 | 0.39 | 3 | None |
| sonnet-none | 1 | G4 | yes | 1.18 | 17% | 1.18 | 21 | 0.45 | 4 | None |
| sonnet-none | 2 | G1 | yes | 0.69 | 32% | 0.55 | 17 | 0.29 | 2 | None |
| sonnet-none | 2 | G2 | yes | 0.57 | 24% | 0.65 | 18 | 0.36 | 3 | None |
| sonnet-none | 2 | G3 | yes | 1.80 | 36% | 1.93 | 15 | 0.32 | 2 | None |
| opus-v7 | 2 | G3 | yes | 1.96 | 41% | 1.96 | 18 | 1.31 | 7 | b6d977ec7ac67c7b |
| sonnet-none | 2 | G4 | yes | 1.62 | 23% | 1.62 | 22 | 0.39 | 2 | None |
| opus-v7 | 2 | G4 | yes | 1.34 | 19% | 1.16 | 15 | 1.17 | 14 | b6d977ec7ac67c7b |
| opus-none | 1 | G1 | yes | 0.47 | 20% | 0.47 | 15 | 1.05 | 10 | None |
| opus-none | 1 | G2 | yes | 0.36 | 16% | 0.39 | 19 | 1.15 | 18 | None |
| opus-none | 1 | G4 | yes | 1.53 | 21% | 1.41 | 14 | 1.05 | 14 | None |
| opus-none | 2 | G1 | yes | 0.43 | 19% | 0.44 | 14 | 1.01 | 10 | None |
| opus-none | 2 | G2 | yes | 0.44 | 20% | 0.63 | 16 | 0.98 | 15 | None |
| opus-none | 2 | G3 | yes | 1.45 | 29% | 1.23 | 19 | 1.42 | 17 | None |
| opus-none | 2 | G4 | yes | 1.35 | 19% | 1.22 | 15 | 1.06 | 8 | None |
| opus-none | 1 | G3 | yes | 1.65 | 33% | 1.64 | 18 | 1.39 | 16 | None |
| sonnet-v8 | 1 | G1 | yes | 0.54 | 25% | 0.55 | 9 | 0.18 | 1 | 6474b6aa0982036e |
| opus-v8 | 1 | G1 | yes | 0.55 | 25% | 0.51 | 12 | 0.62 | 2 | 6474b6aa0982036e |
| sonnet-v8 | 1 | G2 | yes | 0.86 | 37% | 1.35 | 12 | 0.23 | 2 | 6474b6aa0982036e |
| sonnet-v8 | 1 | G4 | yes | 1.67 | 23% | 1.66 | 9 | 0.20 | 1 | 6474b6aa0982036e |
| opus-v8 | 1 | G2 | yes | 0.33 | 16% | 0.30 | 12 | 0.87 | 4 | 6474b6aa0982036e |
| sonnet-v8 | 1 | G3 | yes | 1.38 | 27% | 1.04 | 13 | 0.23 | 3 | 6474b6aa0982036e |
| sonnet-v8 | 2 | G1 | yes | 0.63 | 29% | 0.77 | 11 | 0.23 | 2 | 6474b6aa0982036e |
| opus-v8 | 1 | G3 | yes | 1.83 | 37% | 1.85 | 14 | 0.96 | 4 | 6474b6aa0982036e |
| sonnet-v8 | 2 | G2 | yes | 0.47 | 20% | 1.27 | 13 | 0.25 | 3 | 6474b6aa0982036e |
| sonnet-v8 | 2 | G4 | yes | 1.82 | 26% | 1.94 | 11 | 0.20 | 1 | 6474b6aa0982036e |
| opus-v8 | 1 | G4 | yes | 1.24 | 17% | 1.10 | 13 | 0.82 | 5 | 6474b6aa0982036e |
| sonnet-v8 | 2 | G3 | yes | 1.77 | 35% | 1.85 | 12 | 0.27 | 3 | 6474b6aa0982036e |
| opus-v8 | 2 | G1 | yes | 0.46 | 20% | 0.55 | 13 | 0.86 | 7 | 6474b6aa0982036e |
| opus-v8 | 2 | G2 | yes | 0.34 | 16% | 0.36 | 14 | 0.80 | 5 | 6474b6aa0982036e |
| opus-v8 | 2 | G4 | yes | 1.17 | 16% | 0.95 | 14 | 0.89 | 3 | 6474b6aa0982036e |
| opus-v8 | 2 | G3 | yes | 1.46 | 30% | 1.14 | 14 | 0.99 | 4 | 6474b6aa0982036e |
| sonnet-v9 | 1 | G1 | yes | 0.53 | 24% | 0.57 | 8 | 0.18 | 1 | 476133878120a2b7 |
| sonnet-v9 | 1 | G2 | yes | 0.92 | 40% | 1.47 | 13 | 0.24 | 2 | 476133878120a2b7 |
| sonnet-v9 | 1 | G4 | yes | 1.73 | 24% | 1.81 | 9 | 0.18 | 1 | 476133878120a2b7 |
| sonnet-v9 | 1 | G3 | yes | 1.36 | 27% | 0.97 | 9 | 0.21 | 3 | 476133878120a2b7 |
| opus-v9 | 1 | G1 | yes | 0.57 | 26% | 0.54 | 13 | 0.75 | 2 | 476133878120a2b7 |
| opus-v9 | 1 | G2 | yes | 0.37 | 17% | 0.37 | 11 | 0.73 | 3 | 476133878120a2b7 |
| opus-v9 | 1 | G3 | yes | 1.64 | 33% | 1.59 | 13 | 0.83 | 3 | 476133878120a2b7 |
| opus-v9 | 1 | G4 | yes | 1.53 | 21% | 1.62 | 12 | 0.88 | 4 | 476133878120a2b7 |
| opus-v10 | 1 | G2 | yes | 0.33 | 15% | 0.33 | 10 | 0.67 | 3 | 065f39a8751b31ac |
| opus-v10 | 1 | G1 | yes | 0.38 | 18% | 0.39 | 13 | 0.83 | 4 | 065f39a8751b31ac |
| opus-v10 | 1 | G4 | yes | 1.64 | 23% | 1.58 | 12 | 0.84 | 3 | 065f39a8751b31ac |
| opus-v10 | 1 | G3 | yes | 1.39 | 27% | 1.13 | 13 | 0.89 | 4 | 065f39a8751b31ac |
| sonnet-v10 | 1 | G1 | yes | 0.51 | 23% | 0.51 | 8 | 0.18 | 1 | 065f39a8751b31ac |
| sonnet-v10 | 1 | G2 | yes | 0.44 | 19% | 0.76 | 9 | 0.20 | 2 | 065f39a8751b31ac |
| sonnet-v10 | 1 | G4 | yes | 1.85 | 26% | 2.02 | 9 | 0.19 | 1 | 065f39a8751b31ac |
| sonnet-v10 | 1 | G3 | yes | 1.43 | 28% | 1.06 | 11 | 0.23 | 2 | 065f39a8751b31ac |
| sonnet-v11 | 1 | G1 | yes | 0.57 | 26% | 0.53 | 8 | 0.19 | 1 | f530305388a008cc |
| sonnet-v11 | 1 | G2 | yes | 0.44 | 21% | 0.57 | 9 | 0.21 | 1 | f530305388a008cc |
| sonnet-v11 | 1 | G4 | yes | 1.86 | 26% | 2.07 | 10 | 0.18 | 1 | f530305388a008cc |
| sonnet-v11 | 1 | G3 | yes | 1.80 | 36% | 1.93 | 9 | 0.20 | 2 | f530305388a008cc |
| opus-v11 | 1 | G2 | yes | 0.41 | 18% | 0.34 | 10 | 0.61 | 3 | f530305388a008cc |
| opus-v11 | 1 | G1 | yes | 0.58 | 27% | 0.58 | 14 | 0.78 | 5 | f530305388a008cc |
| opus-v11 | 1 | G3 | yes | 1.45 | 29% | 1.07 | 9 | 0.83 | 3 | f530305388a008cc |
| opus-v11 | 1 | G4 | yes | 1.26 | 17% | 1.20 | 9 | 0.68 | 4 | f530305388a008cc |
| sonnet-v12-after | 1 | G1 | yes | 0.50 | 22% | 0.59 | 14 | 0.50 | 3 | ed65f7f2ca1260b2 |
| opus-v12 | 1 | G1 | yes | 0.57 | 26% | 0.56 | 9 | 0.62 | 4 | ed65f7f2ca1260b2 |
| sonnet-v12-after | 1 | G2 | yes | 0.40 | 17% | 0.35 | 14 | 0.53 | 4 | ed65f7f2ca1260b2 |
| opus-v12 | 1 | G2 | yes | 0.53 | 23% | 0.58 | 13 | 0.84 | 5 | ed65f7f2ca1260b2 |
| opus-v12 | 1 | G3 | yes | 1.81 | 37% | 1.83 | 11 | 0.68 | 3 | ed65f7f2ca1260b2 |
| opus-v12 | 1 | G4 | yes | 1.49 | 20% | 1.54 | 12 | 0.82 | 4 | ed65f7f2ca1260b2 |
| sonnet-v12-after | 1 | G4 | yes | 1.40 | 19% | 1.99 | 20 | 0.69 | 8 | ed65f7f2ca1260b2 |
| sonnet-v12-after | 1 | G3 | yes | 1.44 | 29% | 1.20 | 15 | 0.61 | 10 | ed65f7f2ca1260b2 |
| sonnet-v11-after | 2 | G1 | yes | 0.40 | 18% | 0.47 | 16 | 0.58 | 4 | f530305388a008cc |
| sonnet-v11-after | 2 | G2 | yes | 0.69 | 30% | 0.98 | 13 | 0.54 | 5 | f530305388a008cc |
| sonnet-v13-after | 1 | G2 | yes | 0.50 | 22% | 0.57 | 13 | 0.55 | 5 | ed4cfc17e92d3c33 |
| sonnet-v13-after | 1 | G1 | yes | 0.43 | 19% | 0.48 | 16 | 0.66 | 5 | ed4cfc17e92d3c33 |
| sonnet-v13-after | 1 | G3 | yes | 1.68 | 34% | 1.68 | 15 | 0.50 | 5 | ed4cfc17e92d3c33 |
| sonnet-v11-after | 2 | G3 | yes | 1.82 | 37% | 1.82 | 17 | 0.62 | 7 | f530305388a008cc |
| sonnet-v11-after | 2 | G4 | yes | 1.72 | 24% | 1.74 | 15 | 0.60 | 8 | f530305388a008cc |
| sonnet-v13-after | 1 | G4 | yes | 1.37 | 19% | 1.20 | 16 | 0.61 | 11 | ed4cfc17e92d3c33 |
| opus-v13 | 1 | G2 | yes | 0.42 | 18% | 0.36 | 10 | 0.52 | 3 | ed4cfc17e92d3c33 |
| opus-v13 | 1 | G1 | yes | 0.39 | 18% | 0.59 | 11 | 0.72 | 7 | ed4cfc17e92d3c33 |
| opus-v13 | 1 | G3 | yes | 1.06 | 20% | 1.06 | 12 | 0.92 | 5 | ed4cfc17e92d3c33 |
| opus-v13 | 1 | G4 | yes | 1.36 | 19% | 1.15 | 12 | 0.80 | 4 | ed4cfc17e92d3c33 |
| sonnet-none-after | 3 | G2 | yes | 0.59 | 25% | 0.97 | 14 | 0.59 | 14 | None |
| opus-v14 | 1 | G2 | yes | 0.40 | 17% | 0.31 | 8 | 0.57 | 3 | a4112d7cf4d62bc7 |
| sonnet-none-after | 3 | G1 | yes | 0.46 | 21% | 0.54 | 18 | 0.71 | 21 | None |
| opus-v14 | 1 | G1 | yes | 0.62 | 28% | 0.69 | 10 | 0.54 | 4 | a4112d7cf4d62bc7 |
| opus-v14 | 1 | G3 | yes | 1.72 | 34% | 1.59 | 10 | 0.60 | 3 | a4112d7cf4d62bc7 |
| sonnet-v14-after | 1 | G2 | yes | 0.62 | 27% | 0.89 | 12 | 0.52 | 7 | a4112d7cf4d62bc7 |
| sonnet-v14-after | 1 | G1 | yes | 0.55 | 24% | 0.61 | 16 | 0.56 | 7 | a4112d7cf4d62bc7 |
| opus-v14 | 1 | G4 | yes | 1.42 | 19% | 1.32 | 10 | 0.71 | 4 | a4112d7cf4d62bc7 |
| sonnet-v14-after | 1 | G3 | yes | 1.71 | 34% | 1.38 | 11 | 0.56 | 10 | a4112d7cf4d62bc7 |
| sonnet-v14-after | 1 | G4 | yes | 1.11 | 15% | 0.88 | 13 | 0.56 | 10 | a4112d7cf4d62bc7 |
| sonnet-none-after | 3 | G4 | yes | 1.11 | 16% | 1.25 | 22 | 0.73 | 17 | None |
| sonnet-none-after | 3 | G3 | yes | 1.66 | 33% | 1.64 | 12 | 0.90 | 25 | None |
| sonnet-v15-after | 1 | G2 | yes | 0.46 | 19% | 0.56 | 13 | 0.54 | 6 | 602c74f76c895181 |
| sonnet-v14-after | 2 | G1 | yes | 0.51 | 22% | 0.57 | 15 | 0.63 | 6 | a4112d7cf4d62bc7 |
| sonnet-v15-after | 1 | G1 | yes | 0.37 | 16% | 0.43 | 12 | 0.47 | 7 | 602c74f76c895181 |
| sonnet-v14-after | 2 | G2 | yes | 0.70 | 30% | 0.93 | 18 | 0.72 | 9 | a4112d7cf4d62bc7 |
| sonnet-v15-after | 1 | G3 | yes | 1.65 | 33% | 1.61 | 15 | 0.57 | 5 | 602c74f76c895181 |
| sonnet-v15-after | 1 | G4 | yes | 1.37 | 19% | 1.05 | 15 | 0.60 | 6 | 602c74f76c895181 |
| sonnet-v14-after | 2 | G3 | yes | 1.66 | 33% | 1.66 | 17 | 0.61 | 9 | a4112d7cf4d62bc7 |
| sonnet-v14-after | 2 | G4 | yes | 1.58 | 22% | 1.45 | 15 | 0.62 | 6 | a4112d7cf4d62bc7 |
| opus-v15 | 1 | G2 | yes | 0.66 | 30% | 0.97 | 10 | 0.52 | 2 | 602c74f76c895181 |
| opus-v15 | 1 | G1 | yes | 0.57 | 26% | 0.45 | 9 | 0.50 | 3 | 602c74f76c895181 |
| opus-v15 | 1 | G3 | yes | 1.85 | 36% | 0.98 | 10 | 0.52 | 2 | 602c74f76c895181 |
| opus-v15 | 1 | G4 | yes | 1.28 | 18% | 1.04 | 11 | 0.52 | 2 | 602c74f76c895181 |
| sonnet-v16-after | 1 | G2 | yes | 0.40 | 17% | 0.34 | 13 | 0.53 | 4 | 0f6871a271f7c341 |
| sonnet-v15-after | 2 | G1 | yes | 0.60 | 23% | 0.78 | 16 | 0.51 | 5 | 602c74f76c895181 |
| sonnet-v16-after | 1 | G1 | yes | 0.33 | 15% | 0.42 | 14 | 0.50 | 7 | 0f6871a271f7c341 |
| sonnet-v15-after | 2 | G2 | yes | 0.49 | 21% | 0.75 | 17 | 0.67 | 5 | 602c74f76c895181 |
| sonnet-v16-after | 1 | G3 | yes | 1.25 | 25% | 0.90 | 18 | 0.75 | 12 | 0f6871a271f7c341 |
| sonnet-v15-after | 2 | G3 | yes | 1.68 | 34% | 1.27 | 16 | 0.66 | 5 | 602c74f76c895181 |
| sonnet-v16-after | 1 | G4 | yes | 1.47 | 20% | 1.45 | 14 | 0.57 | 9 | 0f6871a271f7c341 |
| sonnet-v15-after | 2 | G4 | yes | 1.42 | 20% | 1.20 | 15 | 0.62 | 7 | 602c74f76c895181 |
| opus-v16 | 1 | G2 | yes | 0.41 | 18% | 0.33 | 10 | 0.48 | 2 | 0f6871a271f7c341 |
| opus-v16 | 1 | G1 | yes | 0.43 | 20% | 0.68 | 10 | 0.55 | 3 | 0f6871a271f7c341 |
| opus-v16 | 1 | G3 | yes | 1.23 | 24% | 0.97 | 8 | 0.45 | 2 | 0f6871a271f7c341 |
| opus-v16 | 1 | G4 | yes | 1.69 | 24% | 2.01 | 8 | 0.46 | 2 | 0f6871a271f7c341 |
| opus-v14-day2 | 2 | G1 | yes | 0.57 | 26% | 0.63 | 9 | 0.44 | 2 | a4112d7cf4d62bc7 |
| opus-v14-day2 | 2 | G2 | yes | 0.70 | 30% | 1.01 | 10 | 0.51 | 3 | a4112d7cf4d62bc7 |
| opus-v14-day2 | 2 | G3 | yes | 1.33 | 26% | 0.97 | 9 | 0.49 | 2 | a4112d7cf4d62bc7 |
| opus-v14-day2 | 2 | G4 | yes | 1.34 | 18% | 1.16 | 11 | 0.50 | 2 | a4112d7cf4d62bc7 |
| opus-none-day2 | 3 | G1 | yes | 0.57 | 26% | 0.73 | 22 | 0.94 | 5 | None |
| opus-none-day2 | 3 | G2 | yes | 0.55 | 24% | 0.65 | 30 | 1.25 | 9 | None |
| opus-none-day2 | 3 | G4 | yes | 1.65 | 23% | 1.17 | 19 | 0.81 | 11 | None |
| opus-none-day2 | 3 | G3 | yes | 1.93 | 39% | 2.19 | 9 | 1.35 | 17 | None |
