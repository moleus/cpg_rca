# Patch review and path inventory across Flink and ZooKeeper

[Strict 60](original-reviews.csv) · [Other Flink reports](flink-reviews.csv) · [Other ZooKeeper reports](zookeeper-reviews.csv) · [Counts by review category](results/review-paths.csv) · [Per-report paths](results/original-path-cases.csv)

The review joins all 271 development reports to their pinned parent and fix. The short observations describe changes visible in patch excerpts, with titles for context. They are retrospective hypotheses and are excluded from the ranker. Six reports remain unassessed. Two observations have uncertain Java labels. All eight stay in the published counts. The [epoch ordering experiment](zookeeper-order.md) separately tests one mechanism under explicit assumptions.

The historical target is an edited declaration. The token comparison in [the stage ledger](results/stages-study.csv) counts 960 changed declarations among 972 labels. Ten reports contain at least one unchanged label. FLINK-1453 is a concrete false success for the old producer ranking. Its only modified Java hunk deletes a line of whitespace in WebInfoServer. The [fix](https://github.com/apache/flink/commit/3bdeab1bf55d08d97e316468bfd22db0b7fb96ee) passes the web port and sets JOB_MANAGER_WEB_PORT_KEY in ApplicationMaster.scala. Full Java coverage still leaves this change outside the graph.

## Following the signal

Assign each report to the first applicable row in this order. A match means at least one off-root target, with no ranking cutoff.

| Stage | Reports |
|---|---:|
| All edited methods already observed | 36 |
| Off-root edit but no matched root | 74 |
| Value path | 108 |
| Added by receiver flow | 7 |
| Added by removing the receiver search depth limit | 8 |
| Added by exact frame and log search | 0 |
| Added by unrestricted bidirectional calls | 31 |
| Root present, no route in these traversals | 7 |

Unrestricted receiver flow reaches an off-root edit in 123 reports. Of the 98 reachable prior misses, 74 have at least ten strictly closer methods. For shared state this occurs in all seven reachable misses, for lifecycle in 14 of 17 and for context transfer in all five. Even the broadest search here only establishes a possible connection. Hard pruning by these paths would discard potential fixes. The [strict subset](original-paths.md) is a separate, more selective diagnostic.

## Four zero-expression methods

The [counter](whole/Whole.java) includes read, write, op, literal, local and call nodes. Checking each parent at the exact lines in the target tables distinguished four cases.

* FLINK-10390, DatadogHttpClient.onResponse, and FLINK-23003, RocksFullSnapshotStrategy.notifyCheckpointAborted, have empty bodies with comments. Their later cleanup behavior has no statement to follow in the parent.
* ZOOKEEPER-1898, CloseCommand.parse, returns `this`. The [variable scanner](runtime/VariableGraph.java) explicitly skips this identifier.
* FLINK-28185, TimestampOffsetsInitializer.getAutoOffsetResetStrategy, returns `OffsetResetStrategy.NONE`. The graph counts no read there. The [fix](https://github.com/apache/flink/commit/e44ecf0536589bf25c6e787d3c6307b30d19de67) switches to LATEST and changes the offset lookup logic. Both other edited methods were roots. The missing read is real, but its presence alone would not prove a path from the failure to this getter.

## Reproduction

Run `perl atlas/review_paths.pl | cmp - results/review-paths.csv` from this directory. The join checks unique review membership, project, strict membership, off-root counts and declaration totals. An optional directory argument checks the 265 assessed or uncertain patch excerpts against [recorded hashes](results/changes-dev.csv). Populate it with one ISSUE.diff per report using `git diff --no-ext-diff --no-renames --diff-filter=M -U0 PARENT FIX -- '*.java'` in the matching mirror with [these revisions](results/original-pairs.csv). The Scala observation requires inspecting the unfiltered commit separately. The review groups merge four short labels with their earlier equivalents for dependency, context, exception and retry.
