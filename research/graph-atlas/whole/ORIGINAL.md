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

**Completed 231/231.** All 2,307,800 file occurrences were parsed, yielding 20,492,590 declarations, 431,516,471 nodes and 596,461,149 edges. Every one of the 835 edit labels maps uniquely. Of these, 832 have expressions and 768 are outside the roots. There are 68 reports without matched seeds. The compiler reports 1,392 syntax diagnostics. Of 117,542,394 source invocations, 67,329,844 resolve to project declarations, 28,983,538 have another executable symbol, 21,141,623 are uncertain and 87,389 are unvisited.

| Traversal | Reports reached / 231 | Edits reached / 768 | Top 10 pessimistic | Top 10 optimistic | Prior overlap |
|---|---:|---:|---:|---:|---:|
| Values | 86 | 300 | 6 | 22 | 16 |
| Receiver | 91 | 325 | 8 | 26 | 17 |
| Receiver, unlimited | 99 | 347 | 8 | 26 | 18 |
| Exact frames and log calls | 88 | 312 | 14 | 22 | 17 |
| Calls both ways | 126 | 515 | 1 | 31 | 22 |

Among the 49 strict Flink reports, values reach 33, receiver paths reach 35, unlimited receiver reaches 39 and bidirectional calls reach 48. All four have zero pessimistic Top-10 hits by distance. Exact frames and log calls reach 35 and give two such hits.

## All 271 parents

Across 2,331,018 Java file occurrences there are 20,721,952 declarations, 20,660,337 bound methods, 437,754,711 nodes and 604,805,121 edges. All 972 edited declarations map uniquely, 968 contain expressions, 82 are roots and 890 are outside the roots. The original producer Top 10 contains 53 off-root labels across 41 reports. Seventy-four reports lack a matched method seed. Thirty-six reports have no off-root label. Both groups stay in the denominator. The 1,464 syntax diagnostics and 21,428,953 uncertain invocations out of 118,976,164 source calls limit semantic coverage even when every file is present.

| Traversal | Reached / 271 | Edits / 890 | Top 10 worst / best ties | Strict reached / 60 | Strict edits / 246 | Strict Top 10 worst / best ties |
|---|---:|---:|---:|---:|---:|---:|
| Values | 108 | 336 | 8 / 30 | 41 | 126 | 0 / 8 |
| Receiver | 115 | 365 | 9 / 34 | 44 | 134 | 0 / 8 |
| Receiver, unlimited | 123 | 430 | 9 / 34 | 48 | 189 | 0 / 8 |
| Exact frames and log calls | 105 | 340 | 19 / 30 | 43 | 129 | 3 / 7 |
| Calls both ways | 152 | 615 | 2 / 40 | 59 | 231 | 0 / 10 |

Two effects point in different directions. Removing the receiver depth limit finds eight more reports and 65 more edits without changing a pessimistic Top-10 hit count. Switching the observation from broad frame invocations to exact frame positions plus log calls reduces report reach by ten, but gains 11 pessimistic hits and loses one against receiver distance. With optimistic ties the ordering reverses (30 versus 34). These data helped design the method and cannot establish general superiority.

### Why exact frames can help without shortening the path

| Strict report | Receiver distance | Closer / through | Exact distance | Closer / through |
|---|---:|---:|---:|---:|
| ZOOKEEPER-2213 | 6 | 130 / 165 | 5 | 5 / 9 |
| FLINK-16262 | 3 | 0 / 17 | 2 | 0 / 9 |
| FLINK-19552 | 2 | 0 / 14 | 4 | 2 / 3 |

In FLINK-19552 the exact-frame route is longer, yet only three methods are at most that far away. The broad search ties the edit with 13 other candidates. ZOOKEEPER-2213 and FLINK-19552 have no off-root edit in the old producer Top 10. The three examples are the complete set of strict pessimistic exact-mode hits. They suggest inspecting tie sizes and competing roots when interpreting a reachability gain.

## Reproduction and integrity

Use the [original commands](../original-graph.md) with JDK 21.0.13. The cloud used local complete Git object stores, a separate RUN and separate checkpoint directories for parallel batches. Heaps ranged from 4,250 to 7,150 MiB. All batches used identical worker classes. Four overlapping runs (FLINK-34225, FLINK-39311, FLINK-39330 and FLINK-39547) gave byte-identical checkpoint data from independent JVMs. FLINK-39330 and FLINK-41247 each have 15,169 Java files.

A second census matched the published file byte for byte. The final unsliced run validated all 271 checkpoint keys, issue identities and target lists. This was a cached verification. It did not rebuild all 271 graphs twice. An independent pass checked call totals, label inventories, off-root distances, bounded and unlimited consistency, positive minima and tie bounds. The two project tables concatenate in census order to exactly the 271 case and 972 target rows of the complete replay. To compare the committed splits after replay, run from graph-atlas.

```sh
for suffix in cases targets
do
  { cat "whole/results/original/zookeeper-$suffix.csv"
    tail -n +2 "whole/results/original/flink-$suffix.csv"
  } | cmp - "$O/original-checkpoints/original-$suffix.csv" || exit 1
done
```
