# Do alternative call-consistent walks improve localization?

**The frozen result remains 23 hits in 79 reports (29.1%).** The unrestricted compatible search also finds 23, exchanging one hit for another. Across all six intakes it finds 65 of 232 against 67 with the checked first path. The most useful diagnostic is the competition for the tenth slot. On all four lost reports the score of the best edited method stayed exactly the same while other candidates overtook it.

[Plan](ALTERNATIVES-PLAN.md) · [Frozen primary result](FOURTEENTH.md) · [Scores](results/alternatives/scores.csv) · [Every report](results/alternatives/cases.csv) · [All projects](results/alternatives/projects.csv) · [Paired comparisons](results/alternatives/paired.csv) · [Reproduction](#methods-and-reproduction)

## Localization on the full candidate lists

The unit is a report with a functional fix. A hit requires at least one uniquely mapped edit in the first ten, using the last rank of each tie. The prior here is the archived initialized score on the expanded inventory. It already contains graph information. These comparisons cannot establish an advantage over text alone.

| Model | Intakes 9–13 / 153 | Intake 14 / 79 | Combined / 232 | Combined MRR@30 |
|---|---:|---:|---:|---:|
| Initialized | 46 | 22 | 68 | .1504 |
| Historical supplied bonus | 44 | 23 | 67 | .1306 |
| First ordinary path, unchecked through 24 | 45 | 23 | 68 | .1322 |
| **First path, checked through 24** | **44** | **23** | **67** | **.1343** |
| Shortest compatible walk through 24 | 45 | 23 | 68 | .1315 |
| **Shortest compatible walk, unrestricted** | **42** | **23** | **65** | **.1291** |
| Exact call sites alone with fallback | 38 | 20 | 58 | .1272 |
| Union of all roots and exact sites | 42 | 23 | 65 | .1291 |
| Prior plus exact-site receiver distance | 46 | 22 | 68 | .1498 |
| Prior plus exact-site value distance | 46 | 22 | 68 | .1496 |
| Receiver distance excluding site owners too | 46 | 22 | 68 | .1498 |

Following a path toward the observation, a stored path has consecutive store and load edges. A supplied path also starts with an argument edge. The historical supplied rule gives 0.25 for an eligible supplied value. The checked rule uses the same bonus for supplied values, otherwise 0.10 for stored values, otherwise 0.32 / (3 + d) for a positive receiver-inclusive distance. It rejects each channel's first witness on conflict. The compatible variants search for a shortest allowed witness on each channel before applying that same formula. The exact-site distance rows use only 0.32 / (3 + d) for the stated channel on production methods outside the original roots. They make no change in reports without exact sites.

| Intake | Reports | Prior | Checked | Walk ≤24 | Walk unbounded | Exact sites with fallback |
|---|---:|---:|---:|---:|---:|---:|
| 9 | 32 | 11 | 12 | 12 | 12 | 10 |
| 10 | 41 | 12 | 9 | 10 | 9 | 8 |
| 11 | 45 | 11 | 10 | 10 | 8 | 8 |
| 12 | 26 | 8 | 9 | 9 | 9 | 8 |
| 13 | 9 | 4 | 4 | 4 | 4 | 4 |
| 14 | 79 | 22 | 23 | 23 | 23 | 20 |

The 153 cases contribute 1,695,631 candidates and 704 edits. The 79 contribute 1,417,292 candidates and 325 edits. All 1,029 edits map uniquely. The total includes 3,112,864 declarations and 59 retained prior keys without a current declaration. Of 71 project and intake combinations, 43 contribute eligible reports. The other rows remain visible. Across 2,552 report and model combinations an independent replay verified every tenth-score block and edit rank. Five checked blocks and one unrestricted block have ties at the boundary. Giving the edit its best tied rank changes no hit in any planned model.

### Paired results and displacement

* On the 153 earlier reports, moving from checked to unrestricted gained one and lost three (project sign flip p = .50). The best edit rose in eight rankings and fell in 58.
* On the 79 primary reports, it gained one and lost one (p = 1). The best edit rose in 11 and fell in 38. Top 1 moved from six to seven, Top 3 from 11 to nine and MRR@30 from .1390 to .1371. The original 80% target required 64 hits.
* Together the changes are +2 and −4 (p = .625). Searching for alternatives through 24 edges gave +2 and −1. Removing that limit then gained one and lost four. FALCON-1402 moved from 290 to 10 and then 11.
* Among the 61 earlier reports with exact sites, using only these sites changed 16 hits to 12. Among the 37 primary reports it changed six to three. With the fallback included, the combined change was zero gains and seven losses across six informative projects (exploratory p = .03125). The union changed no Top 10 outcome. Neither did any of the three exact-site distance variants relative to initialized.

The unrestricted search raised the number of bonuses from 80,557 to 289,966. Bonuses on edited methods grew from 113 to 253. The number of reports with a bonused edit grew from 69 to 105. Of the 36 newly covered reports only two became new hits. On intake 14, 49 reports have a bonused edit. Only 57 are either a prior hit or have any bonused edit, an upper bound for this positive-only rule with these roots. Actual hits total 23. Even an ideal choice of which of those bonuses to retain could not reach 64 without changing the prior, roots or eligibility rule.

| Report | Checked → unrestricted | What changed |
|---|---:|---|
| ZEPPELIN-4072 | 141 → 10 | A conflicting 16-edge value path to the observations gave way to a 19-edge supplied path for removeNote. |
| DRILL-5032 | 355 → 10 | HiveDrillNativeScanBatchCreator.getBatch has a 66-edge compatible value path and a 35-edge receiver path. The supplied bonus wins. |
| ZEPPELIN-2048 | 10 → 17 | Seven competitors each obtained a supplied bonus over seven edges. |
| QPID-2152 | 7 → 11 | Four new supplied competitors displaced createJMXconnector. |
| ROL-2075 | 8 → 19 | Eleven new supplied competitors displaced getAbsoluteUrl. |
| PDFBOX-1323 | 7 → 11 | getawtFont kept its score of .367235. Four competitors with paths of 30–49 edges moved ahead. |

Across the four losses, 25 of the 26 new competitors received the 0.25 supplied bonus and one received the 0.10 stored bonus. Nineteen paths were longer than 24 edges. None revisited a node. These counts concern threshold crossings relative to the best edited score, excluding candidates that were already ahead.

[Competition by issue](results/alternatives/competition.csv) · [Every crossing](results/alternatives/competitors.csv) · [All cutoff scores](results/alternatives/thresholds.csv) · [Score changes](results/alternatives/effects.csv)

### Exploratory check after observing the losses

After publishing the [planned scores](https://github.com/moleus/cpg_rca/commit/60e17bb64af774147bad93ab5f0ef3d0c60a0d89), we removed both fixed bonuses. The only increment is the existing receiver distance term on exactly the same eligible methods, using all original roots. No coefficient was fitted. A matched control uses ordinary BFS distances. We also checked the first ordinary witness without a depth limit while keeping both fixed bonuses and the conflict check.

| Additional rule | Earlier | Intake 14 | All | Combined MRR@30 |
|---|---:|---:|---:|---:|
| First checked, unlimited | 43 | 23 | 66 | .1330 |
| Ordinary receiver distance, unlimited | 45 | 22 | 67 | .1517 |
| Compatible receiver distance, unlimited | 48 | 22 | 70 | .1507 |

Both distance variants give the same hit totals at 24 as at unlimited depth. Compared with initialized, compatible distance gains LENS-342 (13 → 9) and FALCON-1702 (17 → 10), with no losses (p = .50). Against ordinary distance it gains three and loses none (p = .50). Against the unrestricted tiered score it gains 12 and loses seven (p = .395). Neither distance variant changes a single prior hit or miss on intake 14. The small retrospective improvement has no independent confirmation. A future test should freeze the two matched distance variants on unseen projects and keep both Top 10 and reciprocal rank. The two metrics order these variants differently. The earlier cohorts have already informed this comparison, so testing it on those same reports again would not provide independent validation.

[Exploratory results](results/alternatives/distance-groups.csv) · [Individual ranks and thresholds](results/alternatives/distance-cases.csv) · [Code](alternative_distance.py)

## What the full graphs recover

The [original witness study](ORIGINAL-WITNESSES.md) covers 231 Flink and 40 ZooKeeper parent trees. We verified all 271 graph digests, 2,331,018 Java file occurrences, 118,976,164 explicit invocations, 20,721,952 methods, 438,002,507 nodes and 604,998,341 edges. Every one of 75,679,481 arguments had its own direct operand at the enclosing invocation. All 56,083,114 returns reached the recorded invocation. There were zero missing sites and zero operand mismatches. Ordinary search reproduced the capped and unlimited historical distances for 972 edits on each of two channels, including every miss.

Of the 972 edits, 122 in 92 reports are direct observation methods. Of those, 117 have a positive internal value path and 120 a receiver-inclusive path, all consistent within 24 edges. The following diagnostic uses the other **850 edits in 223 reports**. Reports can have edits in both groups.

| Channel and depth | Ordinary | First passes | Earlier subgraph ≤24 | Full compatible | Recovered at same / greater distance | Unresolved conflict | Reports with full compatible |
|---|---:|---:|---:|---:|---:|---:|---:|
| Values ≤24 | 366 | 147 | 164 | 196 | 2 / 47 | 170 | 75 |
| Values unlimited | 384 | 149 | 164 | 241 | 2 / 90 | 143 | 90 |
| Receiver ≤24 | 389 | 174 | 195 | 242 | 3 / 65 | 147 | 86 |
| Receiver unlimited | 469 | 179 | 195 | 342 | 3 / 160 | 127 | 111 |

The comparison is per edit and channel. For every positive distance in [the saved subgraph](../results/recombined.csv), the full walk is at least as short. Two distances on each channel are strictly shorter. Through 24 edges the full graph adds 32 value edits and 47 receiver edits. This adds four and six previously uncovered reports respectively. These report counts use set differences. Other newly reached edits fall in already covered reports. Removing the distance cutoff adds 45 and 100 edits respectively, bringing coverage to 90 and 111 reports. With exact-pair roots alone, the unrestricted walks reach 69 and 146 edits in 26 and 41 reports.

| Earlier subset | Edits | Values first / subgraph / full ≤24 / full unlimited | Receiver first / subgraph / full ≤24 / full unlimited |
|---|---:|---:|---:|
| Strict, 57 reports with off-root edits | 239 | 34 / 41 / 53 / 68 | 41 / 48 / 74 / 114 |
| Trace-free, 55 reports with off-root edits | 236 | 33 / 39 / 51 / 66 | 40 / 46 / 72 / 112 |

The [original strict cohort](ORIGINAL-WITNESSES.md#strict-checkpoint) contains 60 reports and 246 edits before excluding direct roots. The trace-free label identifies 55 of these reports with no contact between an edited method and the earlier trace audit. They can still contain stack traces.

No selected original edit walk revisited a node. In the separate 232 localization reports, among eligible production methods outside the roots, repeats occurred on 325 of 143,611 value walks and 2,185 of 289,966 receiver walks. The counts for the earlier 153 are 270 and 494, and for intake 14 they are 55 and 1,691. A node-only visited set would merge states that this search needs to distinguish.

Those 232 graphs contain 297,026 Java file occurrences, 16,068,210 calls, 64,166,169 nodes and 85,619,370 edges. They passed 7,460,195 argument and 6,709,800 return checks with zero violations. The ordinary traversals match the archived all-method distances. The frozen builders left 59,172 syntax calls without a visited site. The new syntax inventory still records their coordinates. All 723 exact tuples have at least one usable graph node. They identify 729 syntax sites and 728 usable nodes.

Among the 729 matches, the single syntax site without a graph node is the second copy of SequenceMediator.mediate at line 114 in SYNAPSE-1015. The [main file](https://github.com/apache/synapse/blob/dfc7bdf3e7b1813d29af3efbc6e2ee215ec8176f/java/modules/core/src/main/java/org/apache/synapse/mediators/base/SequenceMediator.java#L114) and its [versioned copy](https://github.com/apache/synapse/blob/dfc7bdf3e7b1813d29af3efbc6e2ee215ec8176f/scratch/synapse-2.1-versioned/java/modules/core/src/main/java/org/apache/synapse/mediators/base/SequenceMediator.java#L114) both have Git blob 05480b983b24efac8ba61e2839e797328ac85702. Both declarations remain in the candidate pool. The main copy supplies node 82435. Adding a node for the duplicate would change the historical graph, so we retain the duplicate as a syntax match only.

[Full counts by group, unit and depth](results/alternatives/original-groups.csv) · [Every original edit](results/alternatives/original-walks.tsv.gz) · [Original graph checks](results/alternatives/original.csv) · [Ranking graph checks](results/alternatives/graphs.csv)

## What can be recovered from stack text?

The six intakes contain 1,443 Jira descriptions and 1,609,916 Java file occurrences. All 93,817,393 explicit invocations have start lines. The compiler lacks a valid selector end in 421,920 cases (0.45%). No missing selector occurs among the 9,178 same-name candidate calls for the reported pairs.

Of 17,828 distinct tuples, 11,176 have no caller matching the stem and method, 439 have a caller without the named call, 1,233 have one caller and one same-name call at another line, and 907 other tuples have a name match but miss both coordinates. The remaining 4,073 match. The largest gap therefore precedes the line test. External libraries, synthetic frames, extraction and version differences can all contribute. For example, a unique same-name call at another line may lie on the wrong branch.

| Population | With pairs | Distinct tuples | Both | Start only | Selector only | Neither | Exact / reports | Ambiguous exact | Unique offset |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Original, 271 | 143 | 2,788 | 667 | 0 | 17 | 2,104 | 684 / 112 | 3 | 395 |
| Original strict, 60 | 33 | 618 | 152 | 0 | 5 | 461 | 157 / 24 | 0 | 102 |
| Six intakes, 1,443 | 830 | 17,828 | 4,031 | 20 | 22 | 13,755 | 4,073 / 640 | 31 | 1,233 |
| Earlier primary, 153 | 81 | 1,892 | 400 | 3 | 6 | 1,483 | 409 / 61 | 4 | 109 |
| Intake 14 primary, 79 | 45 | 1,106 | 309 | 5 | 0 | 792 | 314 / 37 | 1 | 80 |

On the original 271 parents all starts are present and 404,050 selector ends are missing. None is missing on a same-name candidate for a reported tuple. The second coordinate covers 17 additional tuples and 16 new caller positions in 14 reports. The same 112 reports have an exact match either way.

The primary rows for intakes 9–13 and 14 are subsets of the six intakes. The original strict row is a subset of the 271 original reports. Ambiguous exact tuples are included in exact, and unique offsets are included in neither. In the six intakes the second coordinate adds 22 caller positions in 21 descriptions and zero newly matched reports. The selector-only count is 22, compared with 4,051 tuples already covered by the start line. There are 17,792 distinct caller positions. Thirty-five carry more than one callee name. In the two ranking cohorts there are 413 and 315 distinct exact graph nodes respectively. The other 134 reports keep the all-root fallback for the pair model.

* FLINK-15308 contains a lambda normalized to main. The receiver of runSecured starts on 967, the selector ends on 968 and the latter matches the reported line at node 2081. The nested parseParameters matches both coordinates on 968 at node 2084.
* DRILL-1058 has two distinct calls on line 62 of visitOp. Three observed getChildren pairs refer to one exact node, 65192. A single getBatch pair refers to 65189. Another getChildren at 59 maps to 65178. The report is a control outside the primary evaluation.

[Position totals](results/alternatives/position-groups.csv) · [Per-report counts](results/alternatives/positions.csv) · [Real controls](results/alternatives/real-controls.csv) · [Synthetic controls](results/alternatives/controls.csv)

### Stress test of missing frames

This exploratory intervention varies only the text available to the additional exact-pair matcher. It holds the historical roots, graph, prior, labels and all candidates fixed. It cannot estimate a real exporter's drop rate or measure the effect of deleting stacks from the entire pipeline. The reports contain selected excerpts. Even full retention means the entire available description. See the [separate operational log audit](FOURTEENTH-QUALITY.md) for missing services, traces before and after injection, repetitions and the archived 30-run study.

We re-extracted the order of every adjacent pair, reproducing all 3,657 original and 24,616 additional occurrences. Count lines with one recognized `at` frame in text order across the entire description, after the same wrap repair. Keep the first or the last k frames. A text break still interrupts adjacency. A pair with caller ordinal i out of n survives a prefix of length i, or a suffix of length n − i + 2. A single retained frame cannot preserve a pair. Reports missing pairs stay in every denominator.

| Reports | Any exact site, full | First 5 | Last 5 | First 10 | Last 10 | First vs last 5, project p |
|---|---:|---:|---:|---:|---:|---:|
| Original 271 | 112 | 73 | 62 | 92 | 88 | 1 |
| Six intakes, 1,443 | 640 | 445 | 305 | 539 | 449 | .00000307 |
| Earlier primary, 153 | 61 | 47 | 22 | 56 | 40 | .000488 |
| Intake 14 primary, 79 | 37 | 26 | 17 | 30 | 29 | .438 |

Of the 640 six-intake reports with an exact site, the first five preserve 69.5% and the last five preserve 47.7%. There are 235 reports with a match under both cuts, 210 only with the prefix and 70 only with the suffix. This is a paired test of where the matching frames occur in the available text. It has 45 projects with a nonzero difference. In intake 14 primary only five projects have nonzero differences. Results for different window sizes and nested cohorts are exploratory.

[Occurrence order](results/alternatives/pair-order.tsv.gz) · [Minimum lengths per report](results/alternatives/retention-cases.csv) · [All window sizes](results/alternatives/retention-groups.csv)

### Do those missing frames change the Top 10?

We repeated the rankings at five frames per description. Of 98 reports with original exact sites, the prefix leaves 22 sets unchanged, 25 empty and 51 partially populated. The suffix leaves eight unchanged, 59 empty and 31 partially populated. A separate traversal resolves every partial set. Empty sets revert to the pre-specified fallback. Reports without any original match stay in the denominator.

| Rule on all 232 | Full | First 5 | Gains / losses vs full | Last 5 | Gains / losses vs full |
|---|---:|---:|---:|---:|---:|
| Exact sites alone with all-root fallback | 58 | 60 | 3 / 1 | 64 | 6 / 0 |
| Union with all original roots | 65 | 65 | 0 / 0 | 65 | 0 / 0 |
| Prior plus exact-site receiver distance | 68 | 68 | 0 / 0 | 68 | 0 / 0 |

**The fallback explains five of the six apparent gains from the suffix.** LENS-342, ZEPPELIN-4072, CONTINUUM-1988, DRILL-5164 and PIG-416 lose all exact sites and revert to the unrestricted all-root result. PIG-1739 keeps three of 18 sites, moving from rank 30 to 6. The all-root model already ranks it fourth. All six gains were already successes with all roots. The remaining miss relative to all roots is SCB-699. The paired project p for 58 to 64 is .0625.

With a prefix, two gains also come from the fallback. QPID-5791 keeps four of 26 sites and rises from 1,000 to nine, even though its all-root rank is 1,209. PHOENIX-4960 keeps three of 14 and falls from seven to 19. The combined prefix change has p = .625. On intake 14 alone the exact-site model goes from 20 to 21 or 23, while union stays at 23 and distance stays at 22.

The evidence supports retaining the other roots. An apparent benefit from a shorter trace can come from switching models when evidence disappears. Distinguish that event from the effect of removing competing sites within a nonempty trace. This experiment provides no reason to truncate the application's logs.

[Clipped ranks and thresholds](results/alternatives/clipped-cases.csv) · [Paired changes](results/alternatives/clipped-groups.csv) · [All 82 graph checks](results/alternatives/clipped-graphs.csv) · [Ordered extraction](../atlas/alternative_order.pl)

## Methods and reproduction

The [plan](ALTERNATIVES-PLAN.md) was pushed before computing the new rankings. The displacement, matched distance and clipping analyses were added afterwards. This is a retrospective comparison on known cohorts. It leaves the original fourteenth result intact. The original 271 parents measure path behavior only. None of their label-selected exports enters the six-intake ranking.

### Graph and evidence semantics

The [observer](Alternatives.java) attaches to the existing Java builder using [scratch classes](../atlas/alternative_build.py). For every Java file in the parent tree, the runner verifies its contents against its Git object ID. The 271 inputs additionally pass the [original checkpoint checks](../atlas/original_witness.py). The original run uses the historical coverage overlay with logInfo disabled. Intakes 9–12 retain the earlier Whole behavior. Intakes 13–14 use VariableCoverage and logInfo with their own production flags. No program or annotation processor from any project runs. For Drill only, the same process-local [JDK recovery](../atlas/fourteenth_parser.py) as in the original fourteenth run is necessary. A syntax-only attempt using stock javac also reproduced the javac VirtualScanner.errPos assertion. The parser fingerprint is checked against the earlier receipts. Identical graph digests verify node, edge and method identities despite changing the observer.

For each emitted argument edge the observer looks up an operand in the actual reversed adjacency of its enclosing call, requiring the identical argument source node. The check covers every argument, including in unreachable regions. Returns must arrive at the recorded invocation node. A violation stops the run. The [shortcut argument](../consistent-walk.md) then applies to unit-cost walks, with store and load resetting the call segment. Matched excursions can be bypassed. The reverse search starts at sorted roots in state zero, sets a bit at return, clears it at store or load, and disallows argument when the bit is set. Both states can be visited at a node. Selected routes may repeat a node in the other state. A repeat count refers to the first chosen shortest walk and need not describe all optimal walks. Open segment ends are permitted. Neither object identity, scheduling nor branch feasibility is inferred.

The independent ordinary traversal uses the same queue and edge order with the bit disabled. Distances through 24 edges must reproduce Whole.search distances and starting nodes for **every** method. On the original labels the entire first short route is compared by node ID, and the unlimited distance against the earlier Extra run. On the 232 reports all historical ordinary distances are checked against the frozen all-method ledgers, including misses. A method needs a positive-distance expression node. Walk searches run to exhaustion. Only the named 24-edge summaries apply a post hoc distance cut. Exact-pair walks use both values and receiver projections. Receiver permits the receiver and unresolvedReceiver edges, and both exclude voidReceiver and indexedBuffer.

We record the start line of every explicit invocation tree before attribution, including nested calls. The second coordinate is the line of the final character of the method select or constructor identifier. It is missing if the compiler cannot give a valid span. Constructors use the canonical callee name `<init>`. Adjacent frames are taken verbatim from the [two previous extractions](../site-pairs.md), including their multiplicities. Report matches use the file stem, normalized caller, reported positive line and callee. Each matching call node enters the independent root set once. Ambiguities retain all candidates. For the shift diagnostic we require no exact hit, a single matching declaration and only one call of that name in it. The shift never supplies roots. Syntax matches without a graph node cannot supply a root. Matching does not establish a common request, runtime type, or exact revision.

All roots retain the original logger calls and stack-method calls or throws. The pair-only score falls back to the new all-root search only if there are no exact sites for the report. The union starts from the combined set, which can choose a different first witness. Pair distance starts from initialized and uses only the receiver-inclusive distance to exact sites. The value restriction and additional caller exclusion are separate sensitivities. In every case the old production and active-role gates remain in force. We retain candidates with zero score and any stale prior keys. The primary metric is worst rank at most ten for at least one uniquely mapped edit. A tie across ten is a miss. Changes are paired by report. Sign-flip tests flip net changes within a project together, assume exchangeability of project signs, and have no multiplicity correction. Several projects share Maven infrastructure.

### Replay on the cloud cache

Use Python 3.13 with both python and python3 available, OpenJDK 21.0.13+9, Perl with HTML::Entities, jq and the same numerical dependencies as [fourteenth](FOURTEENTH.md). Run from research/graph-atlas. The lab cache includes the original complete input trees and receipts, all six pinned intake mirrors, reports and prior files. The two graph runners use the existing Worker with one active processor per JVM. Separate workers may run concurrently subject to memory. If interrupted, the same commands validate per-issue receipts before reuse. The syntax-only pass deduplicates identical path and blob pairs within a project. Its batch size controls compiler memory only. There is no truncation of the project, candidate pool or traversal.

Set `ATLAS` to this directory. `O` is the [original](ORIGINAL-WITNESSES.md) lab root with full-roots, full-replay and both mirrors. `OW` is its verified original-witness scratch including classes, keys and per-parent checkpoints. The original stage uses a scratch copy of the atlas package at [719a931](https://github.com/moleus/cpg_rca/commit/719a931e170ef208fae75537d03a03980bd97442). A subsequent command-line allow-list change to variable_census.py altered an input to the checkpoint fingerprint. Replaying all 271 pinned receipts restored the match. Four historical driver files now include intake 15. All four archived checksums agree with [7ef1042](https://github.com/moleus/cpg_rca/commit/7ef1042f0d4e2d26fc6243e58db2383a8b904df1), and we compared the changes with that revision. We did not include intake 15 in the analyses. Keep the Git history available. `W` is the [six-intake lab root](FOURTEENTH.md#reproduction-and-tables). `ALT_PARSER` is that run's parser-fix directory. Set `ALT_RUN` to a new scratch directory outside the repository. The example uses the cloud cache paths. On a new machine rebuild the historical inputs first.

```sh
export ATLAS="$PWD" O=/workspace/full-lab/original
export OW=/workspace/full-lab/original-witness W=/workspace/full-lab/ninth/w
export ALT_PARSER=/workspace/full-lab/fourteenth/parser-fix
export ALT_RUN=/workspace/full-lab/alternatives-reproduction
for stage in build input original syntax graphs score clipping offline
do
    bash whole/alternatives.sh "$stage" || exit 1
done
```

The [driver](alternatives.sh) uses serial lanes by default. In the cloud, three original workers used heaps of 5,520, 4,660 and 3,580 MiB. The fourth worker handled independent source batches and successively larger graph jobs. The final pass iterates the entire fixed roster, reuses verified per-issue receipts, and requires every report before scoring. Scheduling never changes the graph or candidate set. The 795 Perl checks include subgraph controls. The [Java controls](AlternativeControls.java) cover 10,252 checks including 10,240 comparisons against forward stack enumeration on generated graphs, an 80-edge chain, a required node revisit and an absent or wrong operand. The [synthetic coordinate controls](results/alternatives/controls.csv) cover constructors, a false offset, overloaded callers, duplicate sites and nested calls. The [actual sites](results/alternatives/real-controls.csv) come from the full parent graphs. DRILL-1058 has a separate [control receipt](results/alternatives/control-graph.csv).

The clipping stage reuses identical site sets and the specified empty-set fallbacks. For every other set it rebuilds the graph and verifies the unchanged graph digest, inventory, coordinates, old roots and all four original path channels. These 82 additional jobs used three parallel workers with 2,470 MiB heaps. Their archived [walks](results/alternatives/clipped-walks.tsv.xz) include the site and union channels. The [clipping checks](alternative_clipped.py) reconstruct site subsets from the published order and repeat the rankings.

To recheck the published scores without the cloud inputs, use Python 3.13 and the committed tables from the same revision. The offline stage requires no Java, source mirrors or prior lab files.

```sh
ALT_RUN="$(mktemp -d)" bash whole/alternatives.sh offline
```

The [original graph check](../atlas/alternative_original.py) compares the exported graph identities, distances, route lengths, repetition flags and grouped results with the archived witnesses and subgraph. Verifying actual edge membership from source still requires the full replay. The [independent verifier](alternative_verify.py) uses the standard library, the historical candidate and target tables and the newly exported paths. It reconstructs bonus choices, tenth-score blocks and best edit ranks independently of the NumPy scorer.

### Reading the evidence

* The [original](results/alternatives/coordinates-original.csv) and [intake](results/alternatives/coordinates-intakes.csv) coordinate indexes key the two compressed dictionaries. They store a SHA-256 per reconstructed parent. Files are in sorted pre-fix manifest order excluding module descriptors. Invocation ordinals are one-based in syntax preorder. The [decoder](../atlas/alternative_coords.py) reconstructs each file's calls. With the source mirrors available, run `python -Bm atlas.alternative_coords extract intakes DRILL-1058` or `python -Bm atlas.alternative_coords extract original FLINK-15308`. A missing selector is −1. These archives store line pairs without project sources.
* [Pairs](results/alternatives/pairs.tsv.gz) retain the original multiplicity. [Call sites](results/alternatives/calls.tsv.gz) include same-name candidates outside the reported line. Node IDs and seed flags are blank in the syntax-only population. A zero node in a graph report means an explicit syntax site had no usable graph node. In [report counts](results/alternatives/positions.csv), positions collapse callee names at the same caller and line. The selector-only column counts newly covered tuples. A shift may reflect a different revision or an unrelated call. Its offset is the source line minus reported line.
* [Original walks](results/alternatives/original-walks.tsv.gz) are diagnostic rows for all 972 labels and both channels. The [full-graph ledgers](results/alternatives/original.csv) include site validation counts. Compare these walks with [the earlier subgraph](../results/recombined.csv) by issue, method ID and mode. Positive distance means a path. Missing distance is −1. A direct-root label is excluded only from the off-root comparison.
* For ranking, join [all graph receipts](results/alternatives/graphs.csv), [baseline checks](results/alternatives/baseline.csv) and [walk features](results/alternatives/walks.tsv.xz) to the corresponding intake's methods.tsv.xz by issue and compiler method ID. Channels 0/1 are ordinary, 2/3 are compatible, 4/5 use exact sites only and 6/7 use the union. Even channels use values, odd channels include receiver. Each bit in the flags has an independent meaning. Bit 1 is stored, 2 supplied, 4 failed the call check, 8 repeated a graph node. Absent rows have no positive witness. Empty pair sets omit channels 4–7 and use the explicit model fallbacks. Rows record the start node, distance and flags, without exporting full adjacency.
* [Ranked examples and edits](results/alternatives/top-and-edits.tsv.gz) include every edit and every candidate within ten under any variant. The [thresholds](results/alternatives/thresholds.csv) contain the best edit ID, best and worst tie positions, tenth score, its first and last rank, and the number of bonuses. [Transitions](results/alternatives/transitions.csv) record each changed Top 10 outcome in the selected contrasts. The [effects](results/alternatives/effects.csv) compare edit scores and actual successes after scoring. All project tables count report occurrences, with no averaging over empty groups.
