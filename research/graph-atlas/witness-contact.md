# From the changed statement to the observed call

On the original strict set of 60 reports, 41 have a saved shortest receiver path from an edit outside the input methods. Only **eight** have such a path that touches an old changed line and has no detected call-pair mismatch or ambiguity. Just one of these eight has a witness ending on a reported frame line. Inspecting the next frame shows a different call at that location.

These are after-scoring diagnostics. The patch can test an explanation retrospectively. It cannot supply an input to a deployed ranker.

| Check on a single saved path | Strict values | Strict receiver | No prior edited-method frame, receiver |
| --- | ---: | ---: | ---: |
| Reports | 60 | 60 | 55 |
| Reaches any off-root edit | 38 | 41 | 40 |
| Touches an old changed line | 13 | 16 | 16 |
| Passes the paired call-site check | 24 | 28 | 27 |
| Passes and touches an old changed line | 6 | 8 | 8 |
| Passes and touches an old line or borders an insertion | 9 | 11 | 10 |
| Passes, touches an old line and ends at a logging call | 2 | 4 | 4 |
| Passes, touches an old line and ends on a reported frame line | 1 | 1 | 1 |
| The latter also agrees with the adjacent callee name | 0 | 0 | 0 |

[Summary](results/strict-contact-summary.csv) and [all 1,476 records](results/strict-contact.csv) include two modes and three paths per edit. Rows above overlap. Require every condition on one route before counting the report. The alternative simple receiver paths via instance fields pass and touch an old line in eight reports. Static-field alternatives reach 17 reports but none passes the paired-call check. A rejected witness leaves other paths open. No method is removed.

## Three different failure modes

* **FLINK-15308**. The 16-step witness for method 43516 starts at a changed compression flag getter, passes through the factory field and a control edge, then through a constructor parameter and the gate's decompressor field. The recorded caller line 581 in [SingleInputGate](https://github.com/apache/flink/blob/444a54437070870c0217d73656566274414e72fa/flink-runtime/src/main/java/org/apache/flink/runtime/io/network/partition/consumer/SingleInputGate.java#L578-L585) checks for null. The adjacent callee in the report is [decompressToIntermediateBuffer](https://github.com/apache/flink/blob/444a54437070870c0217d73656566274414e72fa/flink-runtime/src/main/java/org/apache/flink/runtime/io/network/buffer/BufferDecompressor.java#L59-L61), called on line 582 in the parent. A corruption exception inside decompression cannot be explained by that null check alone. A version difference is possible. Keep both line and callee evidence.
* **FLINK-15437**. The edited write of dynamicPropertiesEncoded at 409 reaches the same instance field's read at 574 and the call on 571. The [pinned source](https://github.com/apache/flink/blob/267f59017bf14a30bf5f70a94d85f800def92109/flink-yarn/src/main/java/org/apache/flink/yarn/cli/FlinkYarnSessionCli.java#L555-L574) has a blank line at the reported position 557. The patch also changes how overrides enter the configuration used to deploy. Reading the same property when saving a file does not establish that the override reached deployment.
* **FLINK-22966**. The two changed [accessors](https://github.com/apache/flink/blob/aef798d7c85b397a96bd20b2ecec9ab105177551/flink-runtime/src/main/java/org/apache/flink/runtime/checkpoint/StateAssignmentOperation.java#L519-L576) can return their null initializers if the loop never sees state. The saved paths stop at the two calls on 294 and 297. The [caller](https://github.com/apache/flink/blob/aef798d7c85b397a96bd20b2ecec9ab105177551/flink-runtime/src/main/java/org/apache/flink/runtime/checkpoint/StateAssignmentOperation.java#L280-L303) stores both returns in local variables and calls isEmpty on line 300, exactly where the exception was reported. Following local definitions past a nearer stack call matters here. Both patched returns substitute an empty list.

## How to verify

[The reader](atlas/witness_hunks.pl) verifies patch hashes and reads zero-context old ranges. A point needs the edited owner, path and method range. Pure additions count separately if either neighboring line touches the path and the insertion is inside the method. Pair arguments and returns within each segment separated by a store or load, checking the result against the [cloud tables](whole/ORIGINAL-WITNESSES.md). An empty stack of paired sites is allowed. Unresolved calls, receiver aliasing, control feasibility and cross-thread order remain open.

[The frame reader](atlas/caller_lines.pl) checks all 271 description digests. It keeps adjacent stack lines after conservative wrap repair, breaking at intervening text. The [2,788 distinct pairs](results/caller-lines.tsv) represent 3,657 occurrences in 143 reports. A call matches by name at a known caller stem, method and line. Constructors use the JVM name. An endpoint without a usable adjacent callee stays unknown. A logging endpoint means a recognized logging call inside a seed method. The particular event may be absent from the capture.

Use the original Jira cache and the zero-context patch files from the [review](review-paths.md). Run from research/graph-atlas.

```sh
prove atlas/witness_hunks.t
perl atlas/caller_lines.pl "$CACHE" | cmp - results/caller-lines.tsv
perl atlas/witness_hunks.pl "$DIFFS" "$OUT" --strict | cmp - results/strict-contact-summary.csv
cmp "$OUT" results/strict-contact.csv
```

## Full replay across all 271 parents

[All 5,832 records](results/witness-contact.csv) · [Report counts](results/witness-contact-summary.csv) · [Complete graph and variable checks](whole/ORIGINAL-WITNESSES.md)

The strict ledger and summary reproduced byte for byte from the final tables. The full audit covers all 972 edits and checks patch digests for the 265 assessed reports. Six reports without patch assessments retain their structural route flags. Exclude direct roots from the following counts. A report can have both direct and off-root edits.

| Check on a single saved path | Shortest values | Shortest receiver | Simple receiver via instance | Simple receiver via static |
| --- | ---: | ---: | ---: | ---: |
| Reports with a route | 113 | 120 | 112 | 56 |
| With a patch assessment | 110 | 117 | 110 | 55 |
| Touches an old changed line | 46 | 50 | 47 | 13 |
| Also passes the paired-call check | 27 | 32 | 30 | 2 |
| Also ends on a reported frame line | 7 | 9 | 8 | 2 |
| Also agrees with its adjacent callee | 1 | 3 | 4 | 0 |

An additional check asks whether a **different path** can survive when the first one fails. [Searching again](consistent-walk.md) recovers 21 additional edited methods on the exported receiver edges.

```sh
perl atlas/witness_hunks.pl "$DIFFS" "$OUT" | cmp - results/witness-contact-summary.csv
cmp "$OUT" results/witness-contact.csv
```
