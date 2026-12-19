# Which prior fixes need more than a local value path?

[60 patch readings and proposed controls](original-reviews.csv) · [Per-report measurements](results/original-strict.csv) · [All 271 labels by mechanism](mechanisms.csv) · [Full graph protocol](original-graph.md)

The original 271 reports include 60 remote reports without a visible stack target. All 246 edited method labels in those 60 are outside the original graph seeds. There are 49 Flink reports and 11 ZooKeeper reports. We compared the cached report titles, modified Java hunks and original labels for this subset. Each modified-Java diff has the same SHA-256 as [the previous ledger](results/changes-dev.csv). New files and non-Java changes are outside that hash. For each case the review records a proposed mechanism, a patch observation and one way to disprove it. The contrast column is a test design. See [previous probes](reviews.csv) and [counter controls](variables.md) for experiments actually run.

## Baselines before full graph replay

The hypothesis column keeps the earlier coarse tag. The mechanism column uses the patch and must stay outside the predictors. “Retrieved” means the producer candidate set contained at least one changed declaration. Top 10 uses the [original producer model](producer-protocol.md). These are development results.

| Patch mechanism | Cases | Retrieved | Top 10 |
|---|---:|---:|---:|
| Lifecycle and resource ownership | 11 | 10 | 3 |
| Context transferred between components | 7 | 6 | 5 |
| Configuration choices | 7 | 6 | 3 |
| Shared state | 6 | 4 | 2 |
| State restoration | 5 | 3 | 0 |
| Explicit or asynchronous failure handling | 5 | 4 | 1 |
| Representation and conversion | 5 | 5 | 0 |
| Validation | 5 | 4 | 2 |
| Registration and discovery | 4 | 3 | 1 |
| Ordering | 4 | 4 | 0 |
| Uncertain | 1 | 1 | 0 |
| Total | 60 | 50 | 17 |

The old pool contained all edited methods for only 34 reports. Sixteen of the 17 hits displayed a target with a token change. In ZOOKEEPER-2808 the top ten touched a labeled method without that stronger evidence. In FLINK-3032 the production Java change adds classpath logging. Even an exact method hit there would not establish a solution for the dependency conflict.

The [previous variable graph](results/variable-audit.csv) mapped at least one target on 10/60 using the blind file list and 28/60 using ranked files. Positive paths reached a target on 4 and 10 reports respectively. Adding the correct files by hand mapped all 246 labels but reached a target on only 12 reports. The assisted result uses the answer to select files. These are different source subsets and cannot bound a complete graph with additional intermediate methods.

## Contrasts worth preserving

* FLINK-10204 changes one integer copy to two long copies. Deserializing a later record can fail even if the copy and read methods share no resolved call. Track the sequence of fields written to and read from a stream. The operator ID equality change in the same patch is a separate hypothesis.
* ZOOKEEPER-1319 removes only the block comment delimiters around a synchronized update of lastProposed. Inspecting added lines alone would miss the reactivated assignment. Check the effective syntax and its relation to the new epoch.
* FLINK-17341 changes iteration over live slots to iteration over allocation IDs. FLINK-29576 changes how concurrently serialized results are collected. A shared field alone cannot show whether another operation mutated the same collection during an iteration.
* FLINK-10482 has a reachable counter update despite a Top-10 miss. The [controlled reproduction](variables.md) separates a failed mutation from the later check. In FLINK-19816 and FLINK-24789 the continuation or close order must also be reconstructed.

## Reproduction

The first command requires only the published tables. The second additionally checks the modified Java hunks using the original Git mirrors. Once a full or repository-specific replay has been published, the optional final argument selects original, zookeeper or flink and appends the measured columns. A partial repository fails the size check.

```sh
perl atlas/original_review.pl | cmp - results/original-strict.csv
perl atlas/original_review.pl "$O" | cmp - results/original-strict.csv
perl atlas/original_review.pl - original > "$O/strict-replay.csv"
```
