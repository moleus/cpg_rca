# Which changed lines does the graph reach?

A method can contain many independent computations. A route into one of them may have nothing to do with the fix. On the 28 eighth reports we compared every saved expression witness with the zero-context patch, after ranking. We used the direct Git parent in each case. The patch and these labels never enter a score.

| Root and traversal | Target methods reached, of 228 | Reports reached, of 28 | Witness touches an edited old line, reports | With a field store and load, methods |
|---|---:|---:|---:|---:|
| Logs only | 9 | 6 | 2 | 8 |
| Values | 11 | 8 | 3 | 9 |
| Receiver | 15 | 9 | 3 | 13 |
| Broad roots | 16 | 10 | 3 | 13 |
| Exact frames | 11 | 8 | 2 | 10 |

Each row uses the full project and the original 24-step search. The witness is the stored shortest route for that target and mode. A hit on a line requires the same target path, its inclusive method span and the old side of an actual deletion or replacement. We count any node on that witness, including the first expression. We check both old lines bordering a pure insertion separately. These outcomes can overlap across modes.

## Variables and operations

Of the 15 receiver witnesses, 13 pass a parameter declaration, 13 an instance field and two a local declaration. None pass a static field declaration. A variable read in a path need not include its declaration. In particular, reading a constant at the first point does not require the compiler to resolve its external owner. Fourteen routes cross files. These counts describe the selected witnesses. The [controlled programs](project-overlay.md) also demonstrate static transfer and the limits of instance and call matching.

Of 228 method labels, 126 have only insertions inside the old span. AIRAVATA-699 accounts for 118 of those 126. Only AIRAVATA-2822 has no deleted or replaced line in any target. A missing operation can be the defect. Requiring a changed old line as a filter would exclude such a case by construction.

## A local value reaches the log but carries the symptom

For [AIRAVATA-2290](https://github.com/apache/airavata/commit/6a63e1860091cd2f40960f9b8294a5594ad88a3c), the correct method ranks first. The shortest values witness starts on line 229. Inspecting all visited expressions adds a match at line 227 in the catch block. The [saved traversal](whole/results/new-methods/AIRAVATA-2290.all.tsv.gz) has these node IDs.

| Producer to consumer | What moves |
|---|---|
| 775465 → 775464 → 775475 | A string literal initializes local msg on line 227. Line 230 reads msg. |
| 559681 → 559682 → 559683 → 559478 | The setter receives the argument and writes TaskStatus.reason, an instance field. |
| 559679 → 559678 → 766693 | The getter reads reason and returns it to GFacEngineImpl on line 595. |

This path explains the displayed reason. The same patch replaces directory preparation at lines 164–165, adds a path guard and changes the object doing the work. Neither old directory line has a reached values expression. Counting the edited error text alone would credit a diagnosis of the directory problem without evidence for it.

## All reached expressions

We checked the complete 89,014-node values projections, including roots in that inventory. Only positive-distance expression nodes contribute to the comparison. Matching all such points by file and range finds 11 target spans, four with an edited line. No reached expression borders a pure insertion. Three matches were already visible on the shortest witnesses, namely the same default in [SQOOP-1400](https://github.com/apache/sqoop/commit/28f5aa03ba182a40e1609a02f389d490f9108147) and [SQOOP-2787](https://github.com/apache/sqoop/commit/b84ebf1e8475946dad2e9e2a83d58280d715ef1c), and the isolation level in [SQOOP-2349](https://github.com/apache/sqoop/commit/b0b7b4779c13101930f402fe3c7d832ea0a503f2). The fourth is the message above. Exact line overlap can still be incidental. Nested spans may share points. Some statements span multiple lines and the compiler reports the starting line.

## Full historical comparison

The [313 earlier reports](results/project-past-hunks.tsv.gz) and the 28 above give 6,275 target and mode combinations. All 1,255 targets overlap an original diff. Of those, 254 only border insertions inside the old method. Replacing an old line and inserting new code have different evidence. Missing overlap with a single shortest witness does not rule out a longer path.

| Mode | Targets reached | Reports reached | Edited line anywhere on witness, targets | Edited line anywhere on witness, reports |
|---|---:|---:|---:|---:|
| Log | 112 | 73 | 25 | 19 |
| Values | 214 | 139 | 49 | 39 |
| Receiver | 361 | 165 | 70 | 44 |
| Wide | 393 | 188 | 79 | 51 |
| Exact | 114 | 75 | 25 | 19 |

Of the 361 receiver witnesses, 143 contain a local, 323 a parameter and 259 an instance field. None contains a static field node. Of the 70 touching edited lines, the counts are 18, 63 and 45 respectively. These categories overlap. Six receiver witnesses pass next to a pure insertion. The graph records static fields even when the chosen shortest path does not visit one.

The only static field on the archived expression witnesses appears in OOZIE-2608, in both log and exact mode. Inspect the [first call](https://github.com/apache/oozie/blob/8343eccf8c654925c1475f7b2e51ae1f28e39a8e/core/src/main/java/org/apache/oozie/service/JPAService.java#L154) and [second call](https://github.com/apache/oozie/blob/8343eccf8c654925c1475f7b2e51ae1f28e39a8e/core/src/main/java/org/apache/oozie/service/URIHandlerService.java#L47). The witness passes JPAService.class into XLog.getLog, then returns to the other call site that actually supplies URIHandlerService.class. It then stores and reads the latter logger at line 87. The return switches callers. The [fix](https://github.com/apache/oozie/commit/5b3766809a48700d6044f3e28706e5da77ae30c1) changes connection property handling at 196–197 and 219. This false path illustrates why the presence of a global field is insufficient.

## Replay

The [verifier](atlas/project_hunks.pl) checks each Git relationship, every target against its parent-side diff, per-mode counts on both pools, and the compressed values projections against the inventory. The [ledger](results/project-hunks.tsv.gz) keeps one row per target and mode, including misses. A zero edge count means there is no recorded positive-distance path. Blank route fields mean the path does not exist in this projection. The three any_value fields count distinct source lines and are filled only for values rows with a complete archived values tree.

```sh
perl atlas/project_hunks.pl "$W" new > "$W/hunks.tsv" &&
gzip -dc results/project-hunks.tsv.gz | cmp - "$W/hunks.tsv"
perl atlas/project_hunks.pl "$W" past > "$W/past-hunks.tsv" &&
gzip -dc results/project-past-hunks.tsv.gz | cmp - "$W/past-hunks.tsv"
```
