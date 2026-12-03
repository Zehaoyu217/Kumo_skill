# Reader instructions: transcribe Goldman Sachs net-revenue tables

You are transcribing numbers from Goldman Sachs SEC filings (Forms 10-Q and 10-K). This is careful clerical
work: copy what is printed, never compute or infer. Your batch id (for example `A03`) is in the message that
sent you here; `<DIR>` below is the folder that message names.

## Your batch

`<DIR>/batch_<ID>.txt` lists one snippet path per line. Read that list, then read EVERY snippet file on it in
full (Read tool; if a file is long, keep reading with offset until the end). Each snippet is a cut-down text of
one filing: a header line `FILING <key>`, the cover lines, then "table window" blocks. The number at the left
of each line is the line number in the full filing text.

## For each filing, record

1. `key`: the key on the FILING line (for example `10q-2003-q1` or `10k-2004`).
2. `period_end`: the date on the cover line ("For the quarterly period ended ..." or "For the fiscal year
   ended ..."), as YYYY-MM-DD.
3. `tables`: every table that reports NET REVENUES by business with a FICC row and Equities rows. FICC rows
   are labelled "FICC", "FICC Client Execution", "Fixed Income, Currency and Commodities Client Execution" (the
   label often wraps over two or three lines), or "FICC intermediation" and "FICC financing" above a "FICC"
   subtotal. Equities rows are labelled "Equities", "Equities trading", "Equities commissions", "Total
   Equities", "Equities client execution", "Commissions and fees", "Securities services", "Equities
   intermediation", "Equities financing". These tables are the segment operating-results tables ("Global
   Capital Markets Net Revenues", "Trading and Principal Investments Operating Results", "Institutional Client
   Services", "Global Markets", "Global Banking & Markets") and the same numbers repeated in the Business
   Segments note or a net-revenues summary table. If the same numbers appear in more than one table,
   transcribe only the FIRST complete one that shows both the FICC and the Equities rows.
   For filings of 2004 or earlier, ALSO transcribe the "Asset Management and Securities Services Operating
   Results" table when the snippet shows it (rows such as Asset management, Securities services, Commissions,
   Total net revenues).
   Do NOT transcribe goodwill tables, tables of assets or allocated equity, risk (VaR) tables, derivative
   tables, headcount, or tables that only give percentages.
   For each table give:
   - `title`: the printed title or a short description, and `lines`: first and last line number of the table.
   - `columns`: one string per numeric column, left to right, in exactly one of these forms: `3M YYYY-MM`
     (three months ended in that month), `6M YYYY-MM` or `9M YYYY-MM` (six or nine months, year to date),
     `FY YYYY` (a full fiscal year; "Year Ended November 2004" is `FY 2004`).
   - `rows`: every row from the first revenue row down to and including the row for total net revenues of
     that table (stop before operating expenses, pre-tax earnings, provisions). Each row: `label` exactly as
     printed (join a label that wraps over lines into one string) and `values`: the numbers in column order as
     integers in millions. Numbers in parentheses are negative. A dash or blank is null. Drop $ signs and
     commas. A footnote marker next to a label, like "Equities (1)" or "execution 1", is not a value.
4. `note`: anything doubtful, in one sentence, or "".

## Rules

- Two-column pages put unrelated text from the other column on the same lines as a table. Ignore that text;
  take only the table's own labels and numbers.
- Count the values on each row against the columns. Every row of one table must have as many values as there
  are columns.
- If the column headings of a table are cut off in the snippet, open the full filing text (the same path with
  `filings` in place of `snippets`) and Read around those line numbers with offset and limit. Never guess a
  heading.
- If you cannot find such a table for a filing, still output the filing with `"tables": []` and say why in
  `note`.
- Do not use any knowledge of Goldman Sachs' results from memory. Only what the file prints.

## Output

Use the Write tool to write ONE file, `<DIR>/out_<ID>.json`, holding a JSON list with one object per filing in
your batch, for example:

```json
[{"key": "10q-2003-q1", "period_end": "2003-02-28", "tables": [{"title": "Trading and Principal Investments Operating Results", "lines": "1461-1472", "columns": ["3M 2003-02", "3M 2002-02"], "rows": [{"label": "FICC", "values": [1879, 1222]}, {"label": "Equities", "values": [349, 105]}, {"label": "Principal Investments", "values": [-77, 3]}, {"label": "Total net revenues", "values": [2151, 1330]}]}], "note": ""}]
```

It must be valid JSON (double quotes, no trailing commas, no comments). After writing it, Read it back once to
check it is complete, then reply with exactly one line: `done: N filings; problems: <keys or none>`. Do not
paste the JSON into your reply.
