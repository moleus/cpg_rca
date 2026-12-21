# How much evidence did the original root lists leave out?

[Historical protocol](../original-graph.md) · [Trace reconciliation](../stack-repairs.md) · [Root extraction](../atlas/full_roots.py) · [Full graph replay](../atlas/full_replay.py)

**Expanding the evidence gives 20 more reports a starting method. In 18 of them a path reaches an edit. None of the 20 gives a Top 10 hit that survives every ordering of ties.** On the 55 hard reports with no direct method contact in a trace, the most favorable retrospective choice among all eleven traversals can cover only 14 when every tie favors the correct edit.

## Paired development experiment

Keep the full [271 coverage builds](COVERAGE.md) as the reference. The earlier projections had a seed budget of six log methods and ten stack methods, with at most ten log matches saved in each link record. Ten reports already have ten saved log matches and 82 have ten saved stack matches. Reading more rows from these records cannot show what the extractor discarded.

Read each pinned Java manifest in full. Recompute log templates with the same parser as the historical project, caching the method labels and log records by source digest. Verify the archived production log prefix exactly. Keep every matching template across all sources for the new run. Include every method matching a [decoded frame](../results/stack-original.tsv) by file stem and method, including overloads. Preserve earlier stack methods and exact source positions by union. No issue-specific limit is applied. These are possible locations. Matching a method does not prove execution, especially for overloaded methods, duplicate classes and nonproduction sources.

Run the same graph compiler and traversals, retaining all Java files and methods. Check every original graph digest and inventory, ensure all previously observed roots survive and record the changed number of candidate methods with no root role. Check each of 972 edited declarations against the reference. Report edits newly treated as roots separately. For any edit still outside the roots, reject a lost or lengthened route under the same traversal. Count opportunities for reach, ranking gains and losses and changes of direct visibility separately. The original strict group and the [55 reports without a direct trace contact](../results/frame-sensitivity.csv) are fixed before the new run.

## Reproduction in the cloud

Use the original pinned Flink and ZooKeeper mirrors under O, the [archived parser and environment](../ninth-project.md#replay-in-the-cloud), and all available original Jira pages covering the 271 reports. The [fetcher](../atlas/data.py) can retrieve missing pages. The replay verifies each description against its recorded SHA-256. The test uses identical content at 14 paths, including a test source, to check that caching retains every match.

```sh
export RUN="$O/worker" PYTHONHASHSEED=0
python -Bm atlas.test_full_roots "$O" flink
python -Bm atlas.full_roots "$O" zookeeper
python -Bm atlas.full_roots "$O" flink
python -Bm atlas.full_replay "$O" FLINK-16262 FLINK-29816 FLINK-9842 ZOOKEEPER-1319
python -Bm atlas.full_replay "$O"
```

Preserve the two root count tables under O/full-roots, and cases.csv and targets.csv under O/full-replay. The first replay writes pilot tables. The last uses the same content-checked checkpoints and requires all 271 inputs. The SQLite file in O/full-roots holds only derived syntax data. It can be regenerated after the two count tables and final replay have been verified.

### Frozen inputs and compiler

Use the [runner at 16242a7](https://github.com/moleus/cpg_rca/tree/16242a7108056d8caedda9914c7167e796cb894e/research/graph-atlas) in an isolated copy. For exact class bytes, take `whole/Whole.java` and `whole/worker.py` from the [coverage revision](https://github.com/moleus/cpg_rca/tree/fe1290845ba0f04d8c3078d90365deb353613efa/research/graph-atlas) before running the commands above. This excludes the later optional logInfo code. Use JDK 21.0.13, Python 3.13.5, tree-sitter 0.27.0 and tree-sitter-java 0.23.5. Leave ATLAS_INTAKE, WHOLE_SWAP, WHOLE_PLACEBO and WHOLE_CLASSES unset. The archived scripts, Apache build.py and fetch.py and Jira pages can be linked under O at their original relative paths. No project program or annotation processor runs.

All 271 distinct descriptions matched the archived hashes. The 14-path fixture passed twice against one cache entry, including the test path. The negative control rejected a lost route. The rebuilt compiler matched all 21 coverage class files byte for byte.

### What the reports contain

These are excerpts in Jira descriptions. The [line filter](https://github.com/moleus/cpg_rca/blob/61aee5224dc357846c9017a79742b81e2ff782aa/research/rca-evidence/apache/build.py) requires a recognized severity in the first 180 characters and either a clock or the accepted severity prefix. It excludes recognized stack lines. Count each yielded line, and classify ERROR by the first matched severity. For frame counts sum `fixed_frames` in [the reconciled records](../results/wrapped.csv). The 55-report subset requires strict eligibility and zero original and repaired method contacts with the edit. It still includes reports with stacks.

| Fixed reports | Log lines | Median | One line | At most two | No ERROR | Decoded frames | No frames |
|---|---:|---:|---:|---:|---:|---:|---:|
| All 271 | 1,721 | 2 | 119 | 181 | 104 | 6,406 | 76 |
| Strict 60 | 521 | 2 | 22 | 33 | 31 | 1,068 | 22 |
| No method contact 55 | 364 | 2 | 21 | 31 | 28 | 881 | 22 |

To isolate the 2,000-character limit, apply the same filter before slicing the accepted text. Only FLINK-23420 has a longer line (2,763 characters). Replacing its prefix with the complete line in the same three-line input raises matches from two to four in both source scopes. This separate check is outside the strict group. The paired run keeps the historical line filter. The fraction of application events missing before collection cannot be inferred without the corresponding runtime streams.

The two FLINK-23420 projections used identical graph digests and 42 matched stack methods. With the full line, log calls rise from three to eight. All ten edit rows retain identical roles and distances in all eleven traversals. In log-only search the count strictly closer than the first reachable edit rises from 14 to 83. Neither tie convention changes any Top 10 outcome. This test changes just the line slice in an isolated input directory and keeps the remaining roots fixed.

## From reported text to method candidates

[Flink, 231 reports](results/full-roots/flink-roots.csv) · [ZooKeeper, 40 reports](results/full-roots/zookeeper-roots.csv)

The historical parser examined 2,331,018 Java file occurrences across revisions. It recorded 19,692,397 declarations, 868 file syntax flags and zero repeated method keys within files. Its declaration count differs from the compiler inventory used for scoring. Every production prefix through ten matched the archived list in order. The following counts are report-method or report-location pairs. A method can have both roles.

| Fixed reports | Log methods, used → archived → all production → all files | Stack methods | Positive locations including prior | Distinct method roots | No method root |
|---|---:|---:|---:|---:|---:|
| All 271 | 331 → 383 → 532 → 541 | 1,194 → 2,328 | 1,119 → 4,724 | 1,477 → 2,798 | 74 → 54 |
| Strict 60 | 143 → 163 → 208 → 209 | 232 → 466 | 196 → 782 | 364 → 653 | 0 → 0 |
| No method contact 55 | 126 → 142 → 153 → 154 | 214 → 393 | 180 → 649 | 329 → 531 | 0 → 0 |

Log lists grow in 21 reports and stack lists in 132. Their union changes in 142 reports. Another 46 gain only positions. Among the 20 newly seeded reports, 18 gain stack methods alone, one gains log methods alone and one gains both. The expanded run still has 135 reports without log matches, 84 without stack matches and 54 without either. All strict reports already had a log match.

Expanded lists directly cover **40 additional edits in 26 reports**. For 36, a decoded frame agrees on file stem and method. A positive line falls inside 24 of those declarations. For the other 12 the name match alone can be ambiguous. All four new log contacts are production methods outside the saved ten. FLINK-3260 gains transitionState at position 15. FLINK-7523 gains three at positions 27, 38 and 52. This is potential direct visibility, with no credit as a successful traversal.

| Fixed reports | Reports with a root edit | All edits are roots | Root edits | Remaining off-root edits |
|---|---:|---:|---:|---:|
| All 271 | 68 → 92 | 36 → 48 | 82 → 122 | 890 → 850 |
| Strict 60 | 0 → 6 | 0 → 3 | 0 → 7 | 246 → 239 |
| No method contact 55 | 0 → 1 | 0 → 0 | 0 → 1 | 237 → 236 |

Six new strict frame contacts in five reports have a line inside the declaration. The remaining strict contact is the FLINK-3260 log match. The report denominators stay fixed for the graph comparison.

### How often is there no usable starting method?

After expansion, define a missing start as zero log methods and zero stack methods. Compare the observed inputs within the fixed 271. Intervals are 95% Wilson intervals for the two proportions. The exploratory two-sided Fisher tests use report counts, with no adjustment for multiple comparisons or dependence within projects.

| Contrast | First group without a start | Second group without a start | Fisher p |
|---|---:|---:|---:|
| No decoded frame vs at least one | 49/76 (64.5%, 53.3–74.3) | 5/195 (2.6%, 1.1–5.9) | 1.8 × 10⁻²⁸ |
| One accepted line vs more | 30/119 (25.2%, 18.3–33.7) | 24/152 (15.8%, 10.8–22.4) | 0.066 |
| No ERROR vs at least one | 17/104 (16.3%, 10.5–24.6) | 37/167 (22.2%, 16.5–29.0) | 0.276 |

The frame contrast also appears within Flink (44/62 vs 4/169) and ZooKeeper (5/14 vs 1/26). This association partly follows from construction. A frame itself supplies another way to start. The counts measure how often this pipeline can begin searching. They do not measure incident completeness or a causal gain from capturing additional runtime events. The strict selection excludes all reports without a starting method.

## Compiler replay

[Case counts](results/full-roots/cases.csv) · [Edited methods](results/full-roots/targets.csv) · [Paired cases](results/coverage/cases.csv) · [Paired edits](results/coverage/targets.csv)

The pilot ran on FLINK-16262, FLINK-29816, FLINK-9842 and ZOOKEEPER-1319. All four digests match coverage, as do the inventories of 257,694 methods across 29,027 file occurrences. Four of eight edits become frame roots in the three Flink reports. ZOOKEEPER-1319 retains its inputs. FLINK-16262 loses its pessimistic exact-frame Top 10 hit because its sole edit becomes a root. Every previously positive distance to a remaining off-root edit stays positive and at least as short.

**Completed 271/271 reports and 972/972 edits.** The [pilot](https://github.com/moleus/cpg_rca/commit/c0b3d408dbc93890514c6cdfffe3ec93aba134e2) and [strict checkpoint](https://github.com/moleus/cpg_rca/commit/29e25a8dd4b99e959156bc50364478c985773a8f) retain identical rows. Three isolated workers processed disjoint report IDs after the pilot. Each verified its compiler against the frozen class files. The final unfiltered replay checked the consolidated fingerprints and reproduced both case and edit tables byte for byte. All 271 graph digests and inventories matched coverage, including 20,721,952 methods, 438,002,507 nodes, 604,998,341 edges and 118,976,164 explicit invocations and constructions. All edits matched uniquely, 968 with expressions. Counts include repeated files across versions.

### From methods to graph starting points

| Reports | Log calls | Frame calls and throws | Exact frame nodes | Methods outside roots | Reports with a root and an off-root edit |
|---|---:|---:|---:|---:|---:|
| All 271 | 971 → 1,496 | 15,128 → 29,195 | 2,340 → 4,054 | 20,720,473 → 20,719,154 | 161 → 169 |
| Strict 60 | 417 → 581 | 3,479 → 6,518 | 406 → 730 | 3,988,900 → 3,988,612 | 60 → 57 |
| No method contact 55 | 370 → 440 | 3,202 → 5,562 | 385 → 644 | 3,583,020 → 3,582,819 | 55 → 55 |

The compiler matches a starting line inside a source range. In ZOOKEEPER-2213 and ZOOKEEPER-483 the old lists activate one more declaration each than their distinct key counts suggest. After expansion the activated count agrees with the distinct key count in every report. At least one of the three starting node counts changes in 145 reports, including 31 strict and 26 without method contact. The 83 reports with identical inputs retain all shared case fields and target rows.

Twenty reports gain a first starting point and 12 lose their last off-root edit. This leaves eight more opportunities overall. Among the 20 newly searchable reports, some traversal reaches an edit in 18, with five optimistic and zero pessimistic Top 10 hits even when choosing the most favorable mode for each report. All 20 are outside the strict group. The old producer Top 10 overlaps an off-root edit in 41 → 36 reports overall, 17 → 15 strict and 15 → 15 without method contact. This is a change in which edits count, with the old predictions held fixed.

### Reading the paired results

Join case rows by issue and edit rows by issue and method. Keep the original groups throughout. Count an edit when it maps uniquely, has no root role and has positive distance. Count a report once if any such edit is reached. The two Top 10 columns count reports. **Through tie** requires the entire closest target distance group to fit, with `0 < through ≤ 10`. **Before tie** requires a reachable edit and `before < 10`, putting a correct method first among equals. These measure sensitivity to ties. Neither ranks tied methods using the prior.

Each transition shows the control and expanded results with paired gains and losses. A single value means identical membership. “Shorter” counts edits reachable off-root in both runs whose distance decreases. Any lost edit in the reach columns has become a root. Report-level ranking can also deteriorate when new candidates move ahead of an edit.

### All 271 reports

| Traversal | Reports reached | Edits reached | Shorter | Top 10 through tie | Top 10 before tie |
|---|---:|---:|---:|---:|---:|
| `values` | 108→113 (+16/−11) | 336→366 (+56/−26) | 56 | 8→7 (+0/−1) | 30→27 (+5/−8) |
| `receiver` | 115→120 (+17/−12) | 365→389 (+53/−29) | 57 | 9→7 (+0/−2) | 34→30 (+5/−9) |
| `wide` | 118→124 (+18/−12) | 377→403 (+55/−29) | 61 | 6→5 (+0/−1) | 30→28 (+4/−6) |
| `log` | 62→58 (+2/−6) | 232→219 (+3/−16) | 9 | 7 | 11→12 (+1/−0) |
| `exact` | 105→100 (+5/−10) | 340→336 (+23/−27) | 66 | 19→16 (+0/−3) | 30→29 (+3/−4) |
| `calls` | 34→47 (+19/−6) | 57→90 (+42/−9) | 3 | 3→3 (+1/−1) | 22→32 (+12/−2) |
| `backcall` | 30→27 (+5/−8) | 47→70 (+35/−12) | 0 | 4→3 (+0/−1) | 21→17 (+3/−7) |
| `bothcall` | 152→159 (+19/−12) | 615→630 (+55/−40) | 137 | 2→1 (+0/−1) | 40→45 (+11/−6) |
| `deep_values` | 111→119 (+19/−11) | 347→384 (+63/−26) | 59 | 8→7 (+0/−1) | 30→27 (+5/−8) |
| `deep_receiver` | 123→130 (+19/−12) | 430→469 (+68/−29) | 63 | 9→7 (+0/−2) | 34→30 (+5/−9) |
| `deep_bothcall` | 152→159 (+19/−12) | 615→630 (+55/−40) | 137 | 2→1 (+0/−1) | 40→45 (+11/−6) |

### Strict 60

| Traversal | Reports reached | Edits reached | Shorter | Top 10 through tie | Top 10 before tie |
|---|---:|---:|---:|---:|---:|
| `values` | 41→38 (+1/−4) | 126→122 (+2/−6) | 8 | 0 | 8→7 (+1/−2) |
| `receiver` | 44→41 (+1/−4) | 134→129 (+2/−7) | 9 | 0 | 8→7 (+1/−2) |
| `wide` | 46→43 (+1/−4) | 143→138 (+2/−7) | 9 | 0 | 5→4 (+1/−2) |
| `log` | 35→33 (+1/−3) | 102→99 (+2/−5) | 2 | 0 | 2→3 (+1/−0) |
| `exact` | 43→39 (+0/−4) | 129→123 (+1/−7) | 14 | 3→1 (+0/−2) | 7→7 (+1/−1) |
| `calls` | 8→9 (+3/−2) | 13→14 (+4/−3) | 1 | 0 | 3→6 (+3/−0) |
| `backcall` | 13→12 (+1/−2) | 24→22 (+1/−3) | 0 | 0 | 6→4 (+0/−2) |
| `bothcall` | 59→56 (+0/−3) | 231→224 (+0/−7) | 21 | 0 | 10→11 (+3/−2) |
| `deep_values` | 43→40 (+1/−4) | 133→129 (+2/−6) | 8 | 0 | 8→7 (+1/−2) |
| `deep_receiver` | 48→44 (+0/−4) | 189→182 (+0/−7) | 11 | 0 | 8→7 (+1/−2) |
| `deep_bothcall` | 59→56 (+0/−3) | 231→224 (+0/−7) | 21 | 0 | 10→11 (+3/−2) |

### No direct method contact in a trace, 55 reports

| Traversal | Reports reached | Edits reached | Shorter | Top 10 through tie | Top 10 before tie |
|---|---:|---:|---:|---:|---:|
| `values` | 36→37 (+1/−0) | 119→120 (+2/−1) | 7 | 0 | 7→7 (+1/−1) |
| `receiver` | 39→40 (+1/−0) | 126→127 (+2/−1) | 8 | 0 | 7→7 (+1/−1) |
| `wide` | 41→42 (+1/−0) | 135→136 (+2/−1) | 8 | 0 | 4→4 (+1/−1) |
| `log` | 31→32 (+1/−0) | 95→97 (+2/−0) | 0 | 0 | 2→3 (+1/−0) |
| `exact` | 38 | 121→121 (+1/−1) | 12 | 2→1 (+0/−1) | 6→7 (+1/−0) |
| `calls` | 6→8 (+2/−0) | 11→13 (+3/−1) | 1 | 0 | 3→5 (+2/−0) |
| `backcall` | 11 | 22→21 (+0/−1) | 0 | 0 | 4 |
| `bothcall` | 54 | 222→221 (+0/−1) | 20 | 0 | 8→10 (+2/−0) |
| `deep_values` | 38→39 (+1/−0) | 126→127 (+2/−1) | 7 | 0 | 7→7 (+1/−1) |
| `deep_receiver` | 43 | 181→180 (+0/−1) | 10 | 0 | 7→7 (+1/−1) |
| `deep_bothcall` | 54 | 222→221 (+0/−1) | 20 | 0 | 8→10 (+2/−0) |

### Where the result changes

* In FLINK-23866 a third stack method makes an edit reachable through forward calls at distance one. All ten tied candidates fit. ZOOKEEPER-1936 loses a hit under the same traversal because its sole edit becomes a root.
* In FLINK-2009 the best unrestricted receiver distance falls from 37 to 4, crossing the 24-step cutoff. Still, 31 candidates are closer and 54 are at least as close.
* In FLINK-22966 the same distance falls from 15 to 2. The count strictly closer falls from 29,895 to zero. All 79 methods at distance two tie. In FLINK-24789 the distance stays at three while the number strictly closer grows from 5 to 18. These opposite changes cancel in the optimistic count for the 55 reports.
* Of the two lost strict pessimistic `exact` hits, FLINK-16262 becomes directly visible. In ZOOKEEPER-2213 the edit stays at distance five. Counts before and through the tie move from 5 and 9 to 7 and 11. The second loss is a ranking change.

Seven reports with unchanged edit roles have a shorter best path and more candidates through the first correct distance in at least one traversal. Each row gives one such traversal. The number strictly closer grows in four of the seven examples. In the other three the larger tie group accounts for the deterioration.

| Report | Traversal | Best distance | Strictly closer | Through tie |
|---|---|---:|---:|---:|
| FLINK-11662 | `exact` | 8 → 7 | 115 → 105 | 1,431 → 1,476 |
| FLINK-14315 | `receiver` | 7 → 3 | 90 → 25 | 146 → 168 |
| FLINK-23240 | `receiver` | 19 → 15 | 661 → 882 | 2,995 → 3,229 |
| FLINK-25847 | `bothcall` | 7 → 4 | 3,431 → 4,017 | 18,349 → 24,140 |
| FLINK-25941 | `bothcall` | 7 → 4 | 3,492 → 8,048 | 18,673 → 34,804 |
| FLINK-9427 | `receiver` | 8 → 4 | 271 → 173 | 1,363 → 1,634 |
| FLINK-9838 | `log` | 23 → 22 | 1,454 → 1,519 | 4,883 → 5,011 |

As a sensitivity check, keep only the 245 reports where no edit changes role. Unlimited receiver reach rises from 100 to 118 while pessimistic Top 10 falls from nine to seven. Exact-frame reach rises from 84 to 89 and pessimistic Top 10 falls from 17 to 16. The gain in reach survives this check. Expanding the roots alone does not reliably improve ranking.

Across all 271 reports the union of through-tie hits over all modes falls from 25 to 21, with zero gains and four losses. Three lost reports have a newly visible edit and the fourth is ZOOKEEPER-2213. The optimistic union rises from 56 to 62, with 12 gains and six losses. These unions use the answer to select a traversal and are upper bounds for selecting one of these distance rankings.

The 80% target requires 48 of 60 or 44 of 55 reports in the first ten. Unlimited receiver traversal on the strict set goes from 48 reached to 44. Counting direct visibility or reach once per report gives 48 in both runs. In the 55 reports it gives 43 in both. Bidirectional calls still reach 54 of 55 but yield zero through-tie hits and at most ten optimistic hits. These are development diagnostics. Flink and ZooKeeper helped shape the algorithm. Neither reach nor direct visibility establishes a Top 10 result on independent cases.

Even choosing the most favorable traversal separately for each report after seeing the labels, the union of optimistic hits across all eleven modes rises only from 14 to 15 of 60 and from 12 to 14 of 55. The corresponding through-tie unions fall from three to one and two to one. This bounds what selecting among these fixed distance rankings can achieve. A different scoring rule or new runtime evidence could give different results.

### Limits of the comparison

Both arms use the same static graphs and the same reports. This experiment isolates the combined change in log and frame projections. It cannot separate their causal contributions, establish an advantage over a text-only ranker or estimate the fraction of omitted runtime events. Source matches can include unrelated overloads and test code. A patch label identifies an edited method, which can differ from the origin of the fault.

A direct test of the data-quality hypothesis needs paired observations from the same executions. Capture complete request-correlated logs and stacks for the failing version, retain the original excerpts, then replay both views against the same source and candidate pool. Report direct contacts, path reach and Top 10 separately on a fresh set of incidents.
