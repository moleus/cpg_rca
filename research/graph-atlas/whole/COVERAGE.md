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
