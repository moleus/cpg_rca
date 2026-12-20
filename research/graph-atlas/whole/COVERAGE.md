# Why do parsed invocation sites go missing?

The [original replay](ORIGINAL.md) counted 87,389 explicit calls and constructions that had no visit in the expression pass. The count was positive in 229 Flink snapshots and zero in both remaining Flink and all ZooKeeper snapshots. This is a separate endpoint from the 21,428,953 uncertain calls that did reach the visitor.

## Paired diagnostic

Test three potential losses against the original compiler. The [overlay](Coverage.java) scans an initializer even if javac returned no variable symbol, visits the enclosing expression in a qualified class construction and scans the address of a parenthesized assignment destination. The unbound write has no declaration. The enclosing instance can be a receiver, never a resolved argument. Address evaluation alone does not model an array store. An original call counts once in its outermost recovered branch. The post-analysis tree distinguishes calls still attached to that tree from missing identities. Absence of the original tree object does not establish that the compiler deleted the operation.

The [runner](../atlas/coverage_replay.py) compiles into an isolated directory and leaves the original worker and results unchanged. It compares nine small programs, including duplicate classes in different modules, local and field initializers, a shadowed name and an unresolved class. For each pre-fix tree require the same source manifest, file, method, syntax and invocation counts. Require that newly counted visits exactly explain the reduction in missing visits. Repeat the label check, positive-distance traversals and tie accounting. Compare every mode against the corresponding historical report. Count gains and losses separately. Do not equate visiting a call with resolving its target or recovering a true execution.

## Cloud run

Start at research/graph-atlas with the mirrors and baseline classes from the [original protocol](../original-graph.md). Use the same JDK. The first command is a pilot with two clean parents and a high loss parent. The second completes all 271 with priority for the strict cases. Each selected tree is read in full. Both commands use the same atomic checkpoint directory under O. Keep controls.csv, cases.csv and targets.csv from coverage-checkpoints. Keep the existing results intact.

```sh
python -Bm atlas.coverage_replay "$O" FLINK-1115 FLINK-22820 ZOOKEEPER-1319
python -Bm atlas.coverage_replay "$O"
```

## Control checks and pilot

[Controls](results/coverage/controls.csv) · [Per-report counts](results/coverage/cases.csv) · [Per-edit distances](results/coverage/targets.csv)

The cloud run uses JDK 21.0.13, the original training-independent observation lists, all Java blobs in each pinned parent, and a separate output directory. The [overlay](Coverage.java) additionally counts each recovered site by tree kind and by the same attribution test as Whole.invoke. The [runner](../atlas/coverage_replay.py) requires all three attribution totals to agree individually with the changes in the original site counters, in addition to the predeclared checks. No application or annotation processor is executed.

All nine fixture comparisons passed. Initializers recovered two calls, enclosing instances four and assignment destinations two. Of the eight calls, five resolve to source and three remain uncertain. The local, field and shadowing controls retain identical digests. Both complete clean pilot parents, FLINK-1115 and ZOOKEEPER-1319, retain every original summary field. FLINK-22820 recovers all 1,572 missing sites through initializers (1,300 method invocations and 272 constructions). All 1,572 lack an executable binding. The changed declaration in that report was already an observation root. All pilot target distances are unchanged.

The CSVs grow at verified checkpoints. The pilot has three cases and four target rows. The strict checkpoint retains the pilot and includes every strict report. For that group always filter cases by strict = 1 and join targets by issue.

## Strict checkpoint

The 60 strict reports include 49 Flink and 11 ZooKeeper parents. Together they contain 450,947 Java files counted across revisions, 3,989,265 methods and 23,074,339 explicit calls and constructions. The checkpoint contains these reports and the two other pilot parents, giving 62 reports and 249 targets in total.

All 16,838 unvisited sites in the strict group were recovered in 48 Flink parents. They comprise 11,618 method invocations and 5,220 constructions, all within initializers of variables without a symbol. Of these, 15,424 have an enclosing method. Source bindings remain at 13,130,574 and other executable bindings at 5,727,226. Uncertain sites rise from 4,199,701 to 4,216,539. Unvisited sites fall to zero.

Graph digests changed in 51 reports. An enclosing expression or assignment address may contain reads even when it contains no missing invocation. Three ZooKeeper parents with no previously missed calls gained a combined five nodes and ten edges. Two edited initializeHandlers declarations gained expression nodes, seven in FLINK-16626 and six in FLINK-9339. All 246 off-root targets kept their distances across all 11 traversals. No report gained or lost a Top 10 hit under either tie policy.

For exact replication of these graph fingerprints use [the frozen overlay revision](https://github.com/moleus/cpg_rca/tree/fe1290845ba0f04d8c3078d90365deb353613efa/research/graph-atlas), including the matching Whole compiler and worker. The subsequent logInfo change belongs to another experiment. Run the [offline checker](coverage_check.py) from graph-atlas with `python3 -B whole/coverage_check.py --stage strict` for this checkpoint. The default stage requires all 271. It checks case identities, all target distances and their caps, first-distance ties, changes in prior overlap, and each attribution counter.

## Final paired result

**Every previously unvisited site is now counted. All 87,389 remain unresolved. No edit distance or Top 10 outcome changes.** This isolates the effect of this visitor correction on the original development corpus. Other changes to attribution, classpaths or graph edges would need separate measurements.

[Three-parent pilot](https://github.com/moleus/cpg_rca/commit/fe1290845ba0f04d8c3078d90365deb353613efa) · [All strict cases plus pilot](https://github.com/moleus/cpg_rca/commit/2cd5a8915260f9f48344c31147a3f3898fbc44c5) · [Final reports](results/coverage/cases.csv) · [Final targets](results/coverage/targets.csv)

The 231 Flink and 40 ZooKeeper parents contribute 2,331,018 Java file occurrences and 20,721,952 methods. All 972 edited methods matched uniquely. All revisions stayed in the denominator, including 74 with no matched method seed and 36 with no off-root label. Repeated code across revisions counts repeatedly. The counts measure static source sites and cannot estimate the number of runtime calls or missing log records.

| Explicit sites | Original | With overlay | Change |
|---|---:|---:|---:|
| Bound to source | 67,934,596 | 67,934,596 | 0 |
| Other executable symbol | 29,525,226 | 29,525,226 | 0 |
| Uncertain binding | 21,428,953 | 21,516,342 | +87,389 |
| Unvisited | 87,389 | 0 | −87,389 |
| Total | 118,976,164 | 118,976,164 | 0 |

All recoveries are in the 229 affected Flink revisions. The compiler supplied no symbol for 205,818 variables. Of these, 90,221 have initializers. Scanning the initializers recovered 61,537 method invocations and 25,852 constructions. The visitor associated 79,991 recovered sites with an enclosing method and 7,398 with no method. The enclosing-instance and assignment-destination checks recovered zero explicit calls here. Both recovery branches had positive examples in the fixtures. Zero unvisited sites remain in either the attached or detached category.

The graph gained 247,796 nodes and 193,220 edges. Its method-to-method edge count stayed at 65,417,888. There were 4,784 more bound accesses, 90,221 more unbound accesses and 807 more load edges. The new write for a variable without a symbol has no declaration. Recording its initializer does not supply a resolved call target or connect that write to a particular future read.

A separate diagnostic explains the remaining 18 changed graph digests, all in ZooKeeper. Instrumenting the node factory to count nodes by active recovery branch and operation, then repeating all 40 ZooKeeper runs, reproduced all graph digests and original overlay counters. All 42 additional nodes were reads of enclosing expressions under the qualified-construction branch. They contributed 84 extra edges without recovering an invocation.

### All 11 traversals

Each cell gives the same count before and after the correction. **Gains and losses are both zero in every row**, for reached reports, reached edits and either Top 10 tie policy. Reachability requires a uniquely identified off-root edit with a positive distance. Worst ties allow at most ten candidates through the first correct distance. Best ties require fewer than ten strictly closer candidates. All 10,692 target distances, including root targets and missing paths, matched. All 2,981 report-mode pairs retained the same positive-distance pool size, minimum target distance, closer and tied counts, reached edit counts and prior overlap. These checks do not imply that every unlabelled candidate has the same path.

| Mode | Strict reached / 60 | Strict edits / 246 | Strict Top 10 worst / best | All reached / 271 | All edits / 890 | All Top 10 worst / best |
|---|---:|---:|---:|---:|---:|---:|
| `values` | 41 | 126 | 0 / 8 | 108 | 336 | 8 / 30 |
| `receiver` | 44 | 134 | 0 / 8 | 115 | 365 | 9 / 34 |
| `wide` | 46 | 143 | 0 / 5 | 118 | 377 | 6 / 30 |
| `log` | 35 | 102 | 0 / 2 | 62 | 232 | 7 / 11 |
| `exact` | 43 | 129 | 3 / 7 | 105 | 340 | 19 / 30 |
| `calls` | 8 | 13 | 0 / 3 | 34 | 57 | 3 / 22 |
| `backcall` | 13 | 24 | 0 / 6 | 30 | 47 | 4 / 21 |
| `bothcall` | 59 | 231 | 0 / 10 | 152 | 615 | 2 / 40 |
| `deep_values` | 43 | 133 | 0 / 8 | 111 | 347 | 8 / 30 |
| `deep_receiver` | 48 | 189 | 0 / 8 | 123 | 430 | 9 / 34 |
| `deep_bothcall` | 59 | 231 | 0 / 10 | 152 | 615 | 2 / 40 |

For example, unrestricted receiver traversal reaches an edit in 48 of the 60 strict reports. Even optimistic ties place an edit in the first ten in only eight. All 60 miss under worst ties. This illustrates two separate limitations. The missing visits supply no additional executable bindings. Many edits already have a path but compete with too many other declarations.

### Verification

The full run partitioned the frozen census across three workers with disjoint report IDs. All computed the same nine controls. Each completed record was checked against its compiler and input fingerprint before consolidation. A final unfiltered run on the unified checkpoint directory read all 271 records and reproduced all three CSVs byte for byte. The original two project ledgers and the Git census were independently compared with the archived files. Recompiling the original worker in isolation reproduced all 19 class files byte for byte.

From graph-atlas, run `python3 -B whole/coverage_check.py` for the public numerical check. For an independent full build use the frozen version linked above for the compiler and input files, then use the current checker with `--folder "$O/coverage-checkpoints"`. The [pilot controls](results/coverage/controls.csv) are unchanged in the final export.

### Separate queue control

The [controlled Java queue model](QueueControl.java) produced [16 input combinations](../results/queue-control.csv). The eight parent combinations all produced zero entries, skipped the start read and lacked the key at finalization. All eight fixed combinations iterated once. Both reads succeeded in the four cases with a matching root and both failed in the other four. This model checks the effect of the map constructor and the independent root lookup. No Continuum program ran.

For [CONTINUUM-1988](../twelfth-review.md), the [12 edit ranks](results/twelfth/continuum-1988.csv) were calculated over 4,426 candidates in the expanded twelfth view. For each edit and [score](../atlas/project_rank.pl), count every candidate scoring at least as high. The minima for initialized, stored, supplied and distance reproduce 23, 5, 2 and 27 in the [audit](results/twelfth/all-audit.csv). Both methods constructing the empty map have values, receiver and unrestricted receiver distances of nine. An absent path is recorded as −1.

| DefaultContinuum lines | Initialized | Stored | Supplied | Distance |
|---|---:|---:|---:|---:|
| 930–953, buildProjectWithBuildDefinition | 185 | 12 | 8 | 131 |
| 955–982, buildProject | 149 | 11 | 6 | 116 |
| 3369–3381, prepareBuildProjects | 56 | 5 | 2 | 37 |

Only supplied puts both constructor sites in the first ten. The best single supplied rank belongs to the method passing the data onward. The queue example uses a different corpus and ranking rule from the 271-parent comparison.
