# A real series for the skill: Goldman Sachs FICC + Equities net revenues

Everything here builds, checks and uses one real quarterly series with market drivers: 111 fiscal quarters
(1999Q1 to 2026Q3) of Goldman Sachs' net revenues in FICC and in Equities, read from the company's Forms 10-Q
and 10-K, and 22 drivers measured over each fiscal quarter's own window. Nothing downloaded or built is
committed: the filings are the issuer's documents and several market series carry their own licences. The
files land in `$KUMO_CACHE/gsbench` (default `~/.cache/kumo-skill/gsbench`).

## Build the data

```bash
PY=~/.venvs/kumo-sdm/bin/python
python3 fetch_filings.py            # 81 Forms 10-Q (2000Q1 to 2026Q3) and 27 Forms 10-K (1999 to 2025), pdftotext
python3 extract_snippets.py         # cover lines + the windows around each FICC and Equities table row (~9 KB a filing)
python3 make_batches.py <reads>     # two reading passes: A in date order, B interleaved
#   one reader per batch follows READER.md and writes <reads>/out_<batch>.json (Haiku agents, about 100K tokens each)
python3 assemble.py <reads> check   # the two passes must agree on every value; parts must add to totals
python3 assemble.py <reads> build   # gs_revenue.csv: one basis per fiscal year, fourth quarter = year - nine months
python3 fetch_macro.py              # daily series from FRED and Yahoo Finance (needs pandas, yfinance)
python3 build_dataset.py            # gs_quarterly.csv: revenue + drivers over each fiscal quarter's window
```

- Source: `goldmansachs.com/investor-relations/financials` (the 10-Q and 10-K PDFs the company posts; sec.gov
  refuses automated clients that do not declare a contact address). One file, the 10-Q for June 2026, is
  damaged on the site: that quarter is the nine months in the September 10-Q minus the other two quarters, and
  the second-quarter earnings release gives the same numbers (FICC 4,592, Equities 7,416).
- The two reader passes agreed on all 734 values of 107 filings. `assemble.py build` then checks that the three
  quarters add to the printed six and nine months and that cover dates follow the fiscal calendar.
- Restatements: when the next year's 10-Qs restate a year's quarters on new segment definitions, the restated
  quarters and the year total on that same basis are used, so no fiscal year mixes two definitions
  (`assemble.py: year_values`). Seven bases, A to G; the data's README (written by `gsbench.py setup`) gives
  the size of each step where the filings report both.
- Fiscal 1999 to 2002 add the "Commissions" line of another segment (it moved into Equities in 2003): on the two
  years reported both ways the sum reads 1 to 2 percent above the later basis.

## Use it

| File | What it does |
| --- | --- |
| `reference.py`, `reference_table.py` | each recipe the skill names, and simple forecasts, over 16 rolling origins (informal; K1-45 registers it) |
| `report_probe.py` | what the skill's post-fit report says about a forecast of this series |
| `gsbench.py` | the benchmark: four origins, the next 12 quarters hidden, headless sessions with and without the skill, scored by MASE and MAPE by horizon, with a process and diagnosis rubric (two graders) |
| `digest.py`, `show.py`, `trace.py`, `errors.py` | one line per session; what a session delivered; a session's steps; the tracebacks it met |
| `compare.py` | one arm against another (or several pooled) beyond the run-to-run noise: hidden MASE, the graders' totals, single rubric items |
| `floor.py`, `origins.py` | what each session shipped against its simple partner, and by the number of backtest origins |
| `regime.py` | the one place that knows which Sonnet sessions ran after Sonnet's behaviour changed on 2026-12-02 (`<arm>-after`) and which Opus sessions are the control reruns of the day after (`<arm>-day2`) |
| `RESULTS-gs.md` | the benchmark's tables (`gsbench.py report`) |

What `results/` keeps, all of it committed: `runs.jsonl` (one record per session: its three deliverables and the
scripts it left; any other file it wrote by name and size only, because logs and report pages can quote the data),
`scores.jsonl` (accuracy against the hidden quarters, steps, tokens), `commands.jsonl` (every command a session ran and
every file it wrote, for the graders), `grades.jsonl` and `reference.jsonl`. The home folder is written as `~`.

The registered experiments on this series are K1-45 (the route's claims), K1-46 (the ship rule), K1-49 (the
report's folds), K1-50 (the ship rule in the benchmark's sessions) and K1-51 (few backtest origins) in
`experiments/k8.py`; they are skipped where the data has not been built.
