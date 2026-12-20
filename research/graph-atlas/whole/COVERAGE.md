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
