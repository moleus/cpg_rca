# Which call sites get mixed up?

Among [389 shortest receiver paths](first-exit.md) of at most 24 steps from off-root edits, 215 paths on 63 reports have a mismatched call and return. A path can contain several mismatches. Of 249 mismatches, **199 occur inside Flink's Preconditions.checkNotNull**. These represent 132 distinct entry/exit pairs across 55 reports when IDs are scoped to one report. Each of the 199 enters a parameter, reads that precise declaration, yields the read and exits through a different invocation owned by a different method. The parameter is correctly linked. The wrong caller is the source of the spurious transfer. Frequent use of a helper alone is insufficient grounds to discard it.

## A concrete false path

In FLINK-20615 the path from method 43686 enters call 916270 with [connectionId at line 75](https://github.com/apache/flink/blob/86a9af30d2a4792b8d632174a7e91d052d6aadca/flink-runtime/src/main/java/org/apache/flink/runtime/io/network/netty/NettyPartitionRequestClient.java#L75). It follows [the parameter at line 57 through its read at line 61](https://github.com/apache/flink/blob/86a9af30d2a4792b8d632174a7e91d052d6aadca/flink-core/src/main/java/org/apache/flink/util/Preconditions.java#L57-L61), then exits at [call 1421150 in AbstractStreamOperator](https://github.com/apache/flink/blob/86a9af30d2a4792b8d632174a7e91d052d6aadca/flink-streaming-java/src/main/java/org/apache/flink/streaming/api/operators/AbstractStreamOperator.java#L267). The same return cannot go to that second call. The [patch reading](original-reviews.csv) instead points to reuse after a failed connection. The graph contains both edited methods but the connected path gives a misleading explanation.

## How to prune

Reject a crossed return within the current segment. Search again with the [existing call consistency check](whole/ALTERNATIVES.md), resetting at loads and stores. Preserve every candidate and allow other evidence. Of the 191 edited methods whose chosen paths cross this helper, 171 have no other kind of mismatched helper on the chosen path.

| Compatible route for the same method | Edited methods |
|---|---:|
| Found through 24 edges | 61 |
| Found only beyond 24 | 58 |
| None found even without a depth limit | 72 |

These are 191 method/report pairs. Recovery neither guarantees that the replacement carries the failing value nor demonstrates a Top-10 gain. All helper counts here come from Flink. Only the structural rule can be considered for transfer. Eligibility of new projects must never depend on this helper's name.

[Crossings and coordinates](results/crossings62.csv) · [Extractor](atlas/crossings62.pl). Run `prove atlas/crossings62.t`. The replay compares entire node sequences with the independent walk export, verifies each pending return and checks all counts against the [per-path audit](results/witness-contact.csv).
