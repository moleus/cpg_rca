# Can evidence from another method help when the file is missing?

[Fixed plan](file-context-plan.md) · [Code](atlas/file_context.py) · [Paired scores by class](results/file-context-summary.csv) · [Coverage by class](results/file-context-coverage.csv) · [313 previous reports](results/file-context-past.csv) · [28 eighth reports](results/file-context-new.csv)

**No variant gained a Top-10 hit over initialized on either cohort.** These are exploratory replays on known reports. The previous cohort uses the 313 historical predictions from the receiver replay, not the cumulative first-time ledger. The eighth cohort retains the [related reports](receivers-results.md) and has 15 Sqoop cases. Neither sample provides an independent estimate after model selection.

## Method ranks

Bonuses apply only to candidates in files outside the javac input. Self reweights evidence already available at the candidate. Peer receives the maximum signal of another candidate in the same file. File takes the greater of the two per channel. The baseline already uses test and data features. The question is whether **additional** file context helps. Test calls are inferred from pre-existing source. No test execution or runtime value transfer is observed.

| Added evidence | Previous Top-10 / 313 | Gained | Lost | Eighth Top-10 / 28 | Gained | Lost |
|---|---:|---:|---:|---:|---:|---:|
| Initialized | 92 | 0 | 0 | 8 | 0 | 0 |
| Self data | 90 | 0 | 2 | 8 | 0 | 0 |
| Self test | 90 | 0 | 2 | 8 | 0 | 0 |
| Self both | 89 | 0 | 3 | 8 | 0 | 0 |
| Peer data | 91 | 0 | 1 | 8 | 0 | 0 |
| Peer test | 91 | 0 | 1 | 8 | 0 | 0 |
| Peer both | 90 | 0 | 2 | 8 | 0 | 0 |
| File data | 91 | 0 | 1 | 8 | 0 | 0 |
| File test | 90 | 0 | 2 | 8 | 0 | 0 |
| File both | 90 | 0 | 2 | 8 | 0 | 0 |

Peer both changed the best target rank on 192 previous and 20 eighth reports. The one hit gained over self both in the earlier cohort merely recovered a baseline hit. TEZ-203 (validation and configuration) and FLUME-1112 (lifecycle) went from rank 10 to 11. Both lost ground because other candidates received bonuses while none of their targets did. No other class changed its Top-10 count under peer both.

Where all eligible targets lay outside the selected files, peer both went from 31 to 29 hits on 171 earlier reports and stayed at zero on 17 eighth reports. It supported at least one target on 87 and 7 reports respectively. As a descriptive check within these strata it rewarded 127/342 and 10/57 eligible targets, versus 101,329/230,096 and 8,673/20,011 omitted candidates overall. Evidence spreads widely. These method counts weight large reports more heavily and do not establish causal links.

## Source availability at a fixed cap per report

| Cohort | Current | +5 | +10 | +20 | +40 | +80 | +160 | +320 | No eligible method |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Previous, 313 | 110 | 154 | 172 | 197 | 222 | 246 | 265 | 280 | 32 |
| Eighth, 28 | 9 | 11 | 13 | 17 | 20 | 22 | 24 | 26 | 2 |

A cap of 95 is the first with 251/313 covered (250 at 94). A cap of 120 is the first with 23/28 covered (22 at 119). Thus **120** is the smallest single cap covering at least 80% in each cohort, giving 259/313 and 23/28. Pooling alone would suggest 95 (273/341), which misses the eighth cohort's target. These are retrospective costs for making files available. No wider graph was compiled, and source availability does not imply a path or a Top-10 hit.

In case tables, a blank min_extra means no eligible target, 0 means already available, and a positive value is the first necessary addition in the initialized order. The with_N columns count eligible methods, while covered_N counts reports. The supported and targets suffixes count candidate methods and eligible targets receiving the bonus. A method rank of zero means no candidate target. Positive ranks use the worst position of a tie. Hypothesis and stage fields are evaluation labels only. Blank min_cap means the requested coverage is unattainable.

## Reproduce

Use the [file budget cache](file-budget.md) including previous and the numerical eighth replay. Run in this directory with the [pinned packages](requirements.txt) and committed CSV references. The script checks exact upstream and initialized ranks, the saved eighth Top-10 lists, candidate target membership and all four earlier file budgets per report. The tests also verify the published tables.

```sh
export PYTHONHASHSEED=0 LOKY_MAX_CPU_COUNT=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
python3 -Bm atlas.file_context "$W"
python3 -Bm unittest atlas.test_file_context atlas.test_file_budget
```
