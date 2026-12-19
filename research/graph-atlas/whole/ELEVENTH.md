# Eleventh intake of pre-fix Apache projects

[Input specification](../eleventh-inputs.md) · [Frozen test transfer](../project-witness.md) · [Independent replay](ninth_replay.py) · [Cohort checks](eleventh_check.py)

These 313 reports are new. The [historical study](PAST-RANKING.md) happened to have the same size. All runs here use JDK 21, without project builds or annotation processing. No Apache test, snippet or user-provided program runs. A hit means that at least one identified edit in the patch is among the first ten methods, counting ties at their worst position. This endpoint measures localization of edits. It cannot certify the cause of the incident.

## Source and input checks

* All 11 Git pins and the hashes of the 313 selected Jira fields were checked. Replaying all 9,540 records gives 747 with recognizable messages, 391 with unique links, 391 meeting chronology and 313 modifying production Java. Both the project funnel and per-issue links matched the frozen files byte for byte.
* The 313 distinct parent trees contain 523,275 regular Java file occurrences. All matched the published manifests. Qpid contributes 110 reports and 259,492 occurrences. The counts include tests, checked-in generated files and repeated content between parents.
* The cloud cache did not have all the first eight intakes. We reacquired 3,285 issue records in batches by key with the original field projection. All available field commitments matched. Seven project histories were available. For the other 52, depth-two Git fetches of the pinned fixes with the blob:none filter supplied both trees and the old blob IDs. This filter applied only to the historical overlap audit. The 313 new parent trees use complete mirrors and every Java blob is read and hashed. The restored history and the previous 395 reports allowed the original Perl checker to reproduce the complete overlap table byte for byte. It checks the prior 3,680 cases plus the independent 9,066-entry catalogue and its 3,356-entry subset.
* SUREFIRE-694 and QPID-8659 are excluded from the clean group. The resulting 311 include 12 reports with an internal repeat. There are 299 without repeats before difficulty selection. Every input remains in the full denominator.

### Parser correction before viewing any new ranks

The historical parser counted LF only. Java also recognizes standalone CR. The old cache gave multiple overloads a common name and line range, aborting both Surefire and Roller. In [the legacy adapter](../atlas/typed.py) we map each isolated CR to a single LF before both indexing and lazy reads for those two repositories. This preserves byte positions, CRLF and all other bytes. Both affected parse caches and their partial feature projections were set aside and rebuilt. The full compiler always reads the original Git bytes. No weights or label rules changed.

[Line ending audit](line_endings.py) scans the affected legacy production inventories. In Surefire 14 distinct blobs contain standalone CR across 32 file occurrences in 14 parents. Eight blobs had duplicate method keys. In Roller 23 distinct blobs appear 51 times in five parents, with three blobs containing collisions. All keys in these files are distinct after conversion. No such file intersects a changed path in the corresponding fixes.

## Reproduction

Use the [eleventh commands](../eleventh-inputs.md) and its W and RUN variables, including the pinned prior and local prerequisites. For parallel prior jobs isolate the compiler output under vars for each active repository. Projection directories, mirrors and the typed cache remain shared, with disjoint report IDs. From graph-atlas after the feature stage and after copying the three intake CSVs, run the following.

```sh
export PYTHONPATH="$PWD:$PYTHONPATH"
for repo in maven-surefire roller
do
  python3 -B whole/line_endings.py "$W" "$repo" || exit 1
done
(cd whole && python3 -B eleventh_check.py --eligibility)
```

### Input availability and frozen population

The [freeze at b5c5704](https://github.com/moleus/cpg_rca/commit/b5c57044e58b9fc643895dc8fddc9f185ce18f02) contains only [eligibility](results/eleventh/eligibility.csv), [root counts](results/eleventh/root-counts.csv) and [intake checks](results/eleventh/intake-gate.csv). The unchanged historical procedure reproduced all 200 control values. Graph generation could run concurrently because it has no access to patch labels or ranks. Full-graph scoring began only after checking the freeze against the remote ref.

[Counting reports with each type of input](results/eleventh/inputs.csv) shows where representation is lost. A logger means a method matched to a recognized message using template words and severity. A stack match uses the Java file stem and method name, with line proximity affecting order. A line frame is a distinct file stem, method name and positive line number extracted from a description, before project resolution. These counts do not measure complete stack traces, separate requests or original event volume.

| Reports | n | Logger match | Stack match | Line frame | Neither prior match | No expanded input | Old pool Top-10 |
|---|---:|---:|---:|---:|---:|---:|---:|
| All | 313 | 139 | 185 | 205 | 88 | 72 | 66 |
| Primary | 45 | 45 | 24 | 28 | 0 | 0 | 11 |
| Primary except Qpid | 22 | 22 | 9 | 12 | 0 | 0 | 3 |
| Qpid primary | 23 | 23 | 15 | 16 | 0 | 0 | 8 |
| No repeat, primary | 43 | 43 | 22 | 26 | 0 | 0 | 10 |
| Outside broader frames | 37 | 37 | 16 | 20 | 0 | 0 | 8 |

The prior view takes up to six logging methods and ten stack matches. The expanded view removes both limits and includes line frames. Inputs change in 207 reports including 29 primary reports. Of the 88 without prior matches, only 16 gain an input. A frame need not resolve. All 45 primary reports have a match to a logger by construction. The 80% target requires 36 hits across eight projects. This population cannot estimate performance on unmatchable logs. Jira contains excerpts selected by reporters. Only paired original and exported streams can identify losses in transport. See also the [historical context audit](CONTEXT.md).

### Two compiler recoveries

* JDK 21 crashed in Types.sideCast on seven reduced Qpid receiver projections. The [legacy retry](../atlas/slice_inputs.py) expands the same parent lookup beyond 16 added files only for this exception. [The file audit](results/eleventh/legacy-recovery.csv) shows 56 additions. All original paths in each of 95 projections were retained in order. Only QPID-8106 of the seven belongs to the primary group. Both whole-project views already read all files independently of this projection.
* Missing Log4j types led to an assertion in javac Attr.visitYield in KNOX-3519 and KNOX-3252. We supplied a [type-only declaration](../atlas/knox.py) for org.apache.logging.log4j.Level without members, outside the project. Its source and class digests enter the worker fingerprint. The placeholder cannot resolve actual library behavior. Neither report is primary. A separate diagnostic build of KNOX-3519 matched the prior graph digest. No input Java file was dropped.

Run the graph commands in the [specification](../eleventh-inputs.md) per repository. For Knox use the commands below in place of the ordinary graph worker. They handle all 39 parents, with the type supplement restricted to those two revisions.

```sh
python3 -Bm atlas.knox "$W" prior &&
python3 -Bm atlas.knox "$W" all
```

## Coverage before ranking

[Matched coverage](results/eleventh/coverage.csv) combines the [compiler inventories](results/eleventh/graphs.csv) with the [independently reviewed observations](../eleventh-review.md). We reproduced the message, name, opaque identifier, version and review intake tables byte for byte in the cloud. Counts of repeated Java material are over revisions. Each report appears in both graph views.

* The 313 reports contain 1,971 recognized lines, of which 1,536 are distinct within their own report. Only 171 reports have multiple recognized lines. Thirteen have a repeated UUID across distinct unambiguous lines. None meets the two-clock-value check. In the 45 primary reports the corresponding figures are 351 lines, 299 distinct, 24 multiline, three with repeated UUIDs and zero with distinct parsed clock values. Reporter order remains weak evidence for request order.
* For 97 modified paths in the primary population, comparing the recorded pre-fix source against the available first-parent history at reporting time gives 73 identical blobs, 23 different blobs and one absent path. A difference does not establish a version mismatch with the deployed binary.
* Both runs covered all 523,275 file occurrences and 4,633,179 declarations. All 313 pairs matched on source manifests, compiler versions within each pair, graph digests, node counts (91,340,677 total), edges (122,753,003) and method call edges (9,575,858). We checked each compressed projection against its own SHA-256. The 106 pairs with identical input digests also have byte-identical projections.
* The compiler bound 4,335,106 methods. It reported 3,178 syntax diagnostics in 157 parents. Of 23,345,983 explicit invocation sites, 9,702,721 map to declarations, 6,588,778 have another executable symbol, 6,670,784 lack a resolved executable and 383,700 are unvisited. This is coverage of static analysis. It says nothing about how often these paths executed.
* The receiver search starts from matching log calls and invocation or throw nodes in matched stack methods. Uncapping the observations changes at least one such count in 100 reports, including 18 primary (11 Qpid and seven elsewhere). The additional frame coordinates feed [separate exact-line controls](Whole.java). They do not automatically seed receiver traversal. In both runs 89 reports have no receiver seed, including KNOX-2641 where a matching logger method supplies no recognized log call. These cases stay in the denominator. The old initializer can still use stack and other signals.

No comparison here estimates transport loss. The available log lines are excerpts from descriptions of fixed bugs. We do not have a paired application stream and export, nor known request boundaries.

## Frozen graph results

**The test misses its 36/45 target.** Every primary report has a mapped edit. The old pool contains 77 of 171 edited methods. Enlarging the pool maps all 171 but keeps 11 initial hits. Distance weighting loses QPID-5791 at the boundary (7 to 11), with no compensating gain. Removing Qpid leaves both rankings at 3/22.

In each paired cell the left count uses prior roots and the right count uses all roots. Reachability counts any edited method at positive distance, first with up to 24 edges and then without the depth cap. It does not impose a Top-10 cutoff. Distance and hard filtering are Top-10 hits. The latter keeps only uniquely matched old candidates reachable by the receiver walk. Both initializers have the same hit count in each row.

| Group | n | Required | Old / full prior | Reachable | Unlimited | Distance | Hard |
|---|---:|---:|---:|---:|---:|---:|---:|
| Primary | 45 | 36 | 11 / 11 | 12 / 14 | 15 / 17 | 10 / 10 | 5 / 5 |
| Primary except Qpid | 22 | 18 | 3 / 3 | 6 / 7 | 7 / 8 | 3 / 3 | 2 / 2 |
| Qpid primary | 23 | 19 | 8 / 8 | 6 / 7 | 8 / 9 | 7 / 7 | 3 / 3 |
| Unique primary | 43 | 35 | 10 / 10 | 12 / 14 | 15 / 17 | 10 / 10 | 5 / 5 |
| Outside broader frames | 37 | 30 | 8 / 8 | 7 / 9 | 10 / 12 | 8 / 8 | 4 / 4 |
| Clean | 311 | 249 | 65 / 65 | 162 / 167 | 169 / 174 | 64 / 64 | 26 / 28 |
| Intake | 313 | 251 | 66 / 66 | 163 / 168 | 170 / 175 | 65 / 65 | 27 / 29 |

* Expanded observations give two additional primary receiver routes and remove none. QPID-6331 moves from 28,037 to 681 with distance scoring, SYNAPSE-1015 from 361 to 105. Neither crosses ten. Across all reports, distance versus initialized gains two and loses three in both views. The primary change is −2.2 percentage points with a 95% project bootstrap interval of −3.7 to 0.0 and an exact two-sided project sign-flip p of 1.0. There are only eight primary projects and one discordant report.
* Among the 45, pure value reachability changes from 10 to 12, receiver reachability from 12 to 14 and bidirectional call reachability stays at 38. A call chain can connect endpoints without identifying the responsible value. Even giving credit for every reachable edit while keeping all initializer hits gives only 19 / 21 reports under the depth limit or 22 / 24 without it. This upper bound applies to positive bonuses restricted to those receiver routes.
* Hard filtering gains ROL-1916 but loses seven primary hits, including five in Qpid. The baseline Top-10 count of 11 falls to five. Across all 313 reports the expanded hard filter gains six and loses 43. The project sign-flip p is 0.046875, exploratory and unadjusted for multiple comparisons.
* Other primary Top-10 counts are 10 / 10 for stored values, 9 / 9 for argument supply, 11 / 10 for constant supply and 10 / 10 for their combination. Fourteen intake reports have no mapped target in the prior labeling process and remain misses. None of these comparisons identifies the standalone value of a graph over plain text. The historical initializer already combines signals.

[Prior audit](results/eleventh/prior-audit.csv) · [Expanded audit](results/eleventh/all-audit.csv) · [Perl gate](results/eleventh/eleventh-gate.csv) · [Effects against initialized](results/eleventh/paired.csv) · [Changes from expanding input](results/eleventh/expanded-inputs.csv) · [Methods](results/eleventh/methods.tsv.xz) · [Targets](results/eleventh/targets.tsv.gz)

The independent numerical replay checked 4,382 ranks across 4,633,179 candidate rows. The paired tables use exact discordant-pair tests and project sign flips plus 20,000 bootstrap draws over projects when any project has a nonzero change. A one-project interval is degenerate. Counts are more informative for Qpid. The two input views share the same prior, full pool and patch labels. Repeated revisions within a repository are not independent samples.

After the two score runs copy the audit and summary CSVs to whole/results/eleventh. Extract the paired method table once with the following command. Omit the extraction option for offline verification of all released numerical tables.

```sh
perl atlas/ninth_gate.pl --eleventh whole/results/eleventh prior all |
  cmp - whole/results/eleventh/eleventh-gate.csv
(cd whole && python3 -B ninth_replay.py --eleventh --extract "$W" &&
 python3 -B eleventh_check.py)
```

## Pre-fix tests as evidence

The [frozen test-call comparison](../project-witness.md) uses recognized log content to match pre-existing tests. Only calls resolved from test methods to production declarations transfer evidence. It executes no project code. The comparison of interest is initialized plus this bonus versus initialized alone on the 45 primary eleventh reports. Ninth and tenth are historical controls. In all three, selecting at most three methods is part of the frozen rule. Missing evidence counts as abstention and keeps the original denominator.

[Offline check](witness_check.py) joins the published sparse proposal ledgers to method positions and patch labels. It recomputes 11 ranks per report with worst ties and checks the graph digests, resolved call counts and the proposed methods. Use the commands in the protocol for full extraction. To verify the numerical results from whole, run `python3 -B witness_check.py --wave ninth`, changing the wave as needed.

### Ninth control

[Reports](results/ninth/witness.csv) · [Selected links](results/ninth/witness-links.csv) · [Paired comparisons](results/ninth/witness-summary.csv)

All 32 report graphs reproduced, with 15,964 eligible test method occurrences and 55,813 distinct test-to-production pairs summed across parents. The approach finds evidence on 30 reports and selects 63 proposals on 26 reports. None is edited. The 11/32 initial hits stay unchanged. Rotating the test affinities also selects zero edited methods. Direct lexical retrieval selects an edit in three reports, including one initial miss, but its fixed bonus gains no hits. Distance alone and distance with a test bonus both give 12. Forcing test selections to the front loses a hit, giving 10. The test bonus stays at 11/30 on unique primary reports and 9/26 outside the broader frames.

### Tenth control

[Reports](results/tenth/witness.csv) · [Selected links](results/tenth/witness-links.csv) · [Paired comparisons](results/tenth/witness-summary.csv)

All 41 graph digests and 451 ranks reproduced. There are 73,292 eligible test method occurrences and 327,143 test-to-production pairs summed across the revisions. All reports have some transferable evidence. The rule selects 86 proposals across 35 reports and misses every edited method. Rotated evidence selects 91 across 38 reports, also with no edited method. Test and rotated bonuses preserve the initial 12/41, and adding distance gives 11 for both, matching distance alone. Giving test selections priority loses two hits. Lexical retrieval selects an edit in five reports and its bonus gains one hit and loses one. The test bonus preserves 12/40 without repeats and 11/37 outside broader frames.

Across these two historical controls the fixed selection returned 149 proposals but zero edits. Increasing the bonus cannot promote any edited method if no edit is selected. This conclusion concerns these particular log terms, test recognition rules, resolved direct calls and selection cutoff. It does not measure the potential of executing a reproducer.

### Eleventh primary result

[Reports](results/eleventh/witness.csv) · [Selected links](results/eleventh/witness-links.csv) · [Paired comparisons](results/eleventh/witness-summary.csv)

**Adding the test-call bonus leaves 11 hits out of 45. There are zero gains and zero losses.** The 45 rebuilt graphs reproduced the previous digests and baseline rankings. Across them the observer recognized 88,132 test method occurrences and 207,165 distinct test-to-production pairs summed over revisions. Some evidence reaches production in every report. None of the 95 selected methods across 40 reports is an edited declaration. With no selected edit, the union of initialized hits and selected edits is still 11/45. This upper bound for these promotions falls short of 36.

| Group | Reports | With evidence | With selection | Proposals | With selected edit | Initialized hits | With bonus |
|---|---:|---:|---:|---:|---:|---:|---:|
| Primary | 45 | 45 | 40 | 95 | 0 | 11 | 11 |
| Without Qpid | 22 | 22 | 18 | 37 | 0 | 3 | 3 |
| Qpid | 23 | 23 | 22 | 58 | 0 | 8 | 8 |
| No repeats | 43 | 43 | 38 | 91 | 0 | 10 | 10 |
| Outside broader frames | 37 | 37 | 34 | 84 | 0 | 8 | 8 |

* Rotating affinities selects 101 proposals across 41 reports and zero edited methods. Direct lexical retrieval selects 128 across all 45 reports. Its only report with a selected edit is QPID-5372, where it selects two edited methods and improves the best rank from third to second. The report was already a hit.
* The test, rotated and lexical variants all produce 11 hits, also with their selections forced first. Distance gives 10 with or without each bonus. A project interval of zero width from no observed changes does not guarantee a zero effect in the population.
* Across the three waves, 118 distinct reports in 23 projects account for 177,388 test method occurrences and 590,121 resolved test-to-production pairs. Evidence transfers in 116 reports. There are 244 selections across 101 reports and zero edited selections. Rotated evidence selects zero edits among 255 proposals. Direct lexical retrieval selects 10 edited methods among 339 proposals, in nine reports. These are repeated selections across related revisions. Treating them as independent trials would give misleading precision.
* In that retrospective aggregate, initialized and the test bonus both give 34/118, forcing test selections first gives 31 and distance with or without the bonus gives 33. The public replay checked 1,298 ranks over the three waves. See the [independent stage audit](../project-stages.md) for what call connectivity alone can establish.

The failure is at or before selection. These tables do not tell us how often the edited method was in the unfiltered set of related test callees. They cannot distinguish missing test coverage from a bad lexical match, unresolved calls or an overly selective cutoff. None of these diagnostics proves that real application logs would have supplied the missing signal.
