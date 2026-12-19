# Full-tree replay of the original Flink and ZooKeeper reports

[Protocol](../original-graph.md) · [Manifest ledger](results/original/census.csv) · [Inputs](../results/original-pairs.csv) · [Independent review of strict cases](../original-review.md)

These are development data. Distances measure possible paths to pre-fix methods changed by a patch. An edit does not establish a causal mechanism. For a method to count it needs a unique match, no observed role and a positive distance. Pool and rank counts exclude observed declarations. The pessimistic Top-10 count requires at most ten candidates through the best target distance. The optimistic count requires fewer than ten strictly closer candidates. This gap measures the effect of ties. Neither count reranks using the prior. Prior overlap counts reports with a reachable edited method in the old producer Top 10.

The [census freeze](https://github.com/moleus/cpg_rca/commit/cfd4f72da71c2452e1a682ca19a5746f24e9dde3) covers 271 distinct pre-fix trees. We verified first-parent relationships, Java manifests and the absence of nonregular Java entries in existing complete Git object stores. The compiler reads all regular Java blobs, including tests and examples. The census contains 23,218 file occurrences in 40 ZooKeeper revisions and 2,307,800 in 231 Flink revisions. Identical files in different parents count each time. The materialized graph stays in memory. Atomic checkpoints store compact counts and distances per report. Project code and annotation processors do not run.

## ZooKeeper

[40 reports](results/original/zookeeper-cases.csv) · [137 edited declarations](results/original/zookeeper-targets.csv)

The compiler inventoried all 23,218 files, 229,362 declarations, 6,238,240 nodes and 8,343,972 edges. All 137 edited declarations matched uniquely, 136 contain expressions and 122 are outside the roots. Six reports without any method seed remain in the denominator. There were 72 syntax diagnostics. Of 1,433,770 explicit calls, 604,752 resolve to project declarations, 541,688 to other executable symbols, 287,330 remain uncertain and zero went unvisited. Rechecking the 40 input and code fingerprints reproduced identical tables. A separate reconciliation checked every label, role, count, minimum distance and bounded versus unlimited distance.

| Traversal | Reports reached / 40 | Edits reached / 122 | Top 10 pessimistic | Top 10 optimistic | Prior overlap |
|---|---:|---:|---:|---:|---:|
| Values | 22 | 36 | 2 | 8 | 5 |
| Receiver | 24 | 40 | 1 | 8 | 6 |
| Receiver, unlimited | 24 | 83 | 1 | 8 | 6 |
| Exact frames and log calls | 17 | 28 | 5 | 8 | 2 |
| Calls both ways | 26 | 100 | 1 | 9 | 6 |

Removing the receiver depth limit finds 43 additional edited declarations but no additional report. On the 11 strict reports, receiver paths reach 9 and bidirectional calls reach 11. Neither gives a pessimistic Top-10 hit by distance. Exact frames plus log calls reach 8 and give one such hit. Reachability alone is a poor proxy for a short actionable list.

## Flink

[Case ledger](results/original/flink-cases.csv) · [Target ledger](results/original/flink-targets.csv)

Interim snapshots include completed parents in census order. The first 26 include FLINK-41247 with all 15,169 Java files, 140,146 methods and 2,971,086 nodes. The scheduling order deliberately mixes revision sizes. An incomplete snapshot does not estimate overall performance. Work directories use separate output paths and the same compiler classes and sources. The aggregator verifies each key against runner code, class bytes, manifest, observed inputs, labels and prior order before combining rows.
