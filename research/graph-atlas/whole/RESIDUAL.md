# Do words unexplained by the observed sites help?

[Fixed experiment](../twelfth-project.md) · [Code](../atlas/residual.py) · [Tests](../atlas/test_residual.py)

These 118 earlier off-stack reports from 23 repositories are development controls. Keep the new twelfth test separate. Each report counts once. A hit requires an edit in the first ten with ties at the worst rank. A zero is a miss. MRR@30 assigns zero outside ranks 1–30.

**All three joint gains over the prior already occur with residual text alone.** The extra path factors recover SYNAPSE-692 (residual 13 to joint 10) and lose QPID-5791 (10 to 12). The baseline has both. Thus equal totals can conceal a change of cases.

| Wave and ranks | Ledger | Reports | Initialized | Plain | Residual | Joint | Rotated | Joint gains / losses vs initialized |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| [Ninth](results/ninth/residual.csv) | [Links](results/ninth/residual-links.tsv) | 32 | 11 | 11 | 11 | 11 | 9 | 2 / 2 |
| [Tenth](results/tenth/residual.csv) | [Links](results/tenth/residual-links.tsv) | 41 | 12 | 10 | 10 | 10 | 9 | 1 / 3 |
| [Eleventh](results/eleventh/residual.csv) | [Links](results/eleventh/residual-links.tsv) | 45 | 11 | 10 | 10 | 10 | 10 | 0 / 1 |
| Total | | 118 | 34 | 31 | 31 | 31 | 28 | 3 / 6 |

| Ranker | Top 1 / 3 / 10 | MRR@30 | Gains / losses vs initialized | Better / same / worse rank | Edits with evidence | Reports with such edits | Evidence Top 10 | New Top 10 slots (edits) |
|---|---|---:|---|---|---:|---:|---:|---|
| Initialized | 10 / 20 / 34 | 0.14645 | 0 / 0 | 0 / 118 / 0 | — | — | — | — |
| Plain | 10 / 19 / 31 | 0.14173 | 2 / 5 | 42 / 19 / 57 | 442 | 106 | 19 | 304 (5) |
| Residual | 10 / 17 / 31 | 0.13804 | 3 / 6 | 42 / 15 / 61 | 442 | 106 | 20 | 375 (9) |
| Joint | 10 / 17 / 31 | 0.13927 | 3 / 6 | 43 / 15 / 60 | 442 | 106 | 20 | 382 (8) |
| Rotated | 10 / 17 / 28 | 0.13058 | 1 / 7 | 30 / 13 / 75 | 338 | 86 | 13 | 446 (7) |

All 627 edit occurrences mapped. All five ranks were nonzero throughout. Twelve reports lack an edited method with joint evidence and still contribute to every comparison. Evidence Top 10 counts reports before fusion. New slots count candidate occurrences entering from below the initialized cutoff. Multiple edits can enter for an already successful issue.

| Issue changing hit status under joint | Initialized | Plain | Residual | Joint | Rotated |
|---|---:|---:|---:|---:|---:|
| ODE-177 | 31 | 15 | 7 | 7 | 25 |
| ZEPPELIN-2515 | 19 | 28 | 6 | 7 | 36 |
| FALCON-1743 | 16 | 6 | 5 | 5 | 34 |
| JSPWIKI-102 | 4 | 4 | 11 | 11 | 1 |
| ZEPPELIN-2988 | 9 | 20 | 13 | 15 | 14 |
| BROOKLYN-120 | 9 | 17 | 12 | 11 | 13 |
| FALCON-2280 | 7 | 16 | 15 | 16 | 12 |
| FALCON-829 | 10 | 15 | 16 | 15 | 20 |
| QPID-5791 | 7 | 6 | 10 | 12 | 13 |

Joint gains / losses against plain, residual and rotated are 3 / 3, 1 / 1 and 5 / 2. Against initialized, the change is −2.54 percentage points (95% project bootstrap −5.50 to +1.14, two-sided exact paired p = 0.508, project sign-flip p = 0.375). Expanded distance gives 33 and hard filtering 19 including 76 zero ranks. Joint gains / losses against those are 3 / 5 and 18 / 6. These retrospective comparisons cannot establish generalization.

Run the six tests and the first three waves in the [reproduction steps](../twelfth-project.md#what-to-check-in-the-cloud). All checks passed without dropping a report. Across 8,456 sparse ledger rows the target indicators were checked against the published patches, the first evidence ranks and matched target totals against the issue tables, and new slots by the condition `rank <= 10 < prior`. Unmatched targets have no ledger entry. For the denominator use the issue tables. Uncertainty follows [paired inference](inference.py) with 20,000 repository draws.

## Exploratory deletion of query text

Fifty reports have just one recognized message (initialized 14 hits, joint 11). The other 68 give 20 each. Of 60 with ERROR or FATAL, ten have recognized messages on both sides of the first error, six with clocks on all three. These are excerpts in report order.

On the same 118 reports, remove text **only from the extra lexical query**. The prior, graph paths and observed method roles still use the original input. For each row below, replace the two arguments of `query_terms` in the [runner](../atlas/residual.py) with the specified [message list](capture.py) and either the original description or an empty string. Keep the weights fixed and use joint ranks. The full rerun reproduced all four added rankers, their matched edit counts and new entries per report.

| Message list | Description for headers and frames | Reports with matched edit | Top 10 | Gains / losses restoring full query |
|---|---|---:|---:|---|
| template | original | 106 | 31 | 0 / 0 |
| template | empty | 78 | 30 | 1 / 0 |
| empty list | original | 65 | 36 | 3 / 8 |
| error | empty | 28 | 32 | 3 / 4 |
| first | empty | 57 | 27 | 4 / 0 |
| first | original | 97 | 30 | 3 / 2 |
| prefix through first error, all if absent | original | 104 | 30 | 1 / 0 |

Restoring the later lines adds FALCON-1743 against the prefix. Restoring all message text to the headers and frames increases edited-method coverage yet costs five net hits (exact paired p = 0.227). Additional words also promote competitors. These exploratory deletions neither measure collector loss nor justify changing the predeclared twelfth score.
