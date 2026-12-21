# Do extra starting methods change a diagnosis?

This diagnostic uses the frozen limited and all-root projections from waves fourteen and fifteen. It was added after the earlier wave, before scoring the latest graph pairs. Neither the ranking rule nor the primary transfer test depends on this diagnostic. The [script](root_retention.py) reads only the two existing audits and the two observation tables. Run it after the locked comparison from the atlas directory with `python3 -B whole/root_retention.py whole/results/root-retention`.

* Count a report once for reach if at least one uniquely mapped edit has a qualifying positive path. Use the existing value, receiver and unbounded receiver paths. The endpoint for supplied and distance is a rank from one through ten. Both use a fixed initialized ordering plus their existing bonus. A zero is a miss. Keep missing edits and reports with no method matches in the intake.
* In the limited view use the first six matched log methods and ten matched stack methods. Restore all of them together. In the complete view raw positions are also recorded for separate analyses. Compare only endpoints that use the method roots. Require the manifests, digests, declarations, target counts, pools and initialization to agree, and identical endpoints when neither method limit binds.
* Stratify by which limits bind before looking at ranks. The `stack` row has only extra stack methods, the `log` row only extra logger methods and the `both` row restores both. Differences between strata also reflect different reports. Groups are descriptive. No partial effect is inferred within `both`.
* Compare to loss of text earlier in processing. `first` keeps the first recognized log and first recognized frame, `short` keeps up to 128 characters of each accepted message and the first five recognized frames. Reuse the earlier matchers rerun on each variant. Count reports with both, just one or neither type of matched method. These are counts of available methods at the report level. No ranking is replayed on the artificially shortened text.
* Preserve every individual result and count both gains and losses. Report two-sided sign flips of project-level net changes and percentile intervals with 20,000 project resamples. Zero observed changes in a finite cohort do not establish equivalence. Repositories can share code. All tests are exploratory.

## Results across 557 reports

[Protocol checkpoint](https://github.com/moleus/cpg_rca/commit/65d78b57f6adf3a2b92815bd16ca2238d9a841c4) · [Per-report ledger](results/root-retention/cases.csv) · [Raw availability](results/root-retention/availability.csv) · [Paired loss of either source](results/root-retention/availability-change.csv) · [All rank and reach comparisons](results/root-retention/comparisons.csv)

**Earlier cuts and later cuts have different effects.** A first-record intervention removes the last matched method from 100 reports. Removing the later method limits restores 1,387 starting methods and adds nine reports with a path to an edit, with no net ranking gain. These are separate experiments. The 100 reports are not a prediction of how many bugs additional production logs would solve.

### Before matching

| Available information | Logger alone | Stack alone | Both | Neither | At least one |
|---|---:|---:|---:|---:|---:|
| All accepted records | 105 | 124 | 153 | 175 | 382 |
| First log and first frame | 116 | 95 | 71 | 275 | 282 |
| 128 characters and five frames | 79 | 152 | 81 | 245 | 312 |

The paired availability intervals are an additional exploratory calculation after the original counts. With 34 projects the decrease for one log and one frame is 17.95 percentage points (95% project bootstrap interval 14.19 to 26.01). For the 128-character and five-frame limit it is 12.57 points (7.17 to 18.26). No report gained its first match in either intervention. Categories can still switch from both to a single channel. Even among the 87 selected primary reports, whose original inputs all included a matched logger, 18 and 16 respectively lose both sources. These observations are from public descriptions, with no assumption that records share a request.

### After matching

Only 142 reports have additional method roots. Of these, 132 are affected solely by the stack limit, seven solely by the log limit and three by both. Restore 45 logger methods and 1,342 stack methods across the full intake.

| Endpoint | Limited | All | Gains / losses | Reports with changed count or rank | Project p |
|---|---:|---:|---:|---:|---:|
| Value path to any edit | 264 | 273 | 9 / 0 | 20 | 0.25 |
| Receiver path to any edit | 287 | 296 | 9 / 0 | 19 | 0.125 |
| Receiver path without depth limit | 321 | 324 | 3 / 0 | 9 | 0.5 |
| Top 10 with supplier bonus | 137 | 136 | 1 / 2 | 69 | 1 |
| Top 10 with distance bonus | 140 | 140 | 0 / 0 | 106 | 1 |

All nine new receiver hits came from reports with extra stack roots only. They span four projects. Among the 142 affected reports the increase is 6.34 points (2.13 to 13.33). The exact sign test has only four nonzero project blocks. Its minimum two-sided p is 0.125. The bootstrap and sign tests do not support identical inferences in sparse groups.

PIG-416 rose from 158 to 6 with the supplier bonus. DRILL-3555 fell from 4 to 528 and DRILL-6517 from 10 to 1,429. The paired change over all 557 reports is −0.18 points (−0.85 to 0.43). In the latest wave alone, HOP-3942 gained a receiver path with eight more stack methods. Its distance rank improved from 41,370 to 115. Neither rule changed any latest-wave Top 10 membership. These are the two fixed diagnostic rules. The separately locked [transfer result](FIFTEENTH.md) has its own cohort and models.

### Can a message already name the answer?

The [independent location check](../atlas/direct_location.py) scans recognized log and exception header lines outside stack syntax. It promotes a file-and-line match when just one declared method covers the coordinate, preserving the existing ordering within the promoted and remaining groups. [All seven ledgers](results/direct-location) cover 1,534 distinct reports and 18,087,148 candidate rows. The [reproduction commands](../recent-stages.md) use the pinned input for each wave.

Thirty-five reports have at least one coordinate. Twenty-one map to at least one unambiguous method. Twelve identify an edited method. The change in Top 10 is 355 to 358, gaining PHOENIX-4512, PHOENIX-7331 and STANBOL-214. Only four of 240 primary reports contain a coordinate and just one directly identifies an edit. DRILL-7153 moves from 2 to 1. Top 10 remains 69 of 240, with no membership change. In the 91 latest reports the three corresponding counts are six, four and three, with no coordinates in the eight primary reports. This control was run after cohort registration and was excluded from the locked predictions.
