---
id: rep-real-shuffled-top-slow
status: untested
level: run
tested_by:
- K1-49
origin: 'added 2026-12-02 (round 8: a review of the skill on a real series)'
scope: 'K1-49: passes its rule, but q = 0.384 after Benjamini-Hochberg over 135 checks
  (two-sided p = 0.333, one-sample t, n = 16): inconclusive'
---
On Goldman Sachs' quarterly FICC + Equities net revenues (111 fiscal quarters, 15 market drivers with their actual paths for the next 12 quarters, 16 origins), the report with shuffled folds names a slow column (lag-1 autocorrelation 0.9 or more) as the strongest driver at half of the origins or more