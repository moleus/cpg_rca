# How a value leaves an edited method

[Per edit](results/first-exit.csv) · [Per channel and subset](results/first-exit-summary.csv) · [Both sides of the frame](results/endpoint-callers.csv) · [Patch coverage](results/frame-patches.csv)

The original 271 reports are development data. With [expanded observation roots](whole/FULL-ROOTS.md), 122 of 972 edited methods are roots. For the other 850, inspect one saved shortest path of at most 24 edges per traversal. Keep all misses. The distance cap here selects witnesses for inspection. It does not truncate project input. [Unbounded searches](whole/ALTERNATIVES.md) have different reach.

## First entry into a different method

| Channel | Values | With receivers | With receivers, strict | Compatible, all | Compatible and starts on a changed old line, all |
| --- | ---: | ---: | ---: | ---: | ---: |
| Argument to parameter | 258 | 262 | 100 | 83 | 31 |
| Return to call | 49 | 53 | 14 | 37 | 13 |
| Instance write and read | 57 | 71 | 15 | 51 | 13 |
| Static write and read | 1 | 1 | 0 | 1 | 1 |
| Captured local | 1 | 2 | 0 | 2 | 0 |
| Edited methods | 366 | 389 | 129 | 174 | 58 |

The last two columns use receiver paths. Compatibility checks nested argument and return site IDs for ambiguity or mismatch, wherever both are available. An unmatched argument can still enter the wrong call. This check is weaker than a runtime trace. The strict denominator includes 239 off-root edits across 57 of the 60 reports. Of ten compatible strict paths starting on changed old lines, five first enter another method via arguments, four via returns and one via an instance field.

[The extractor](atlas/first_exit.pl) records both the first exit edge and the first entry into another method. It checks field and [local transfers](transfer-edges.md) by declaration ID. In ZOOKEEPER-1513, method 579 returns into a call with no method owner. A static initializer writes maxBuffer. Method 580 reads the same declaration at line 99. Thus the first exit is a return and the first entry is a static load. The one in the table counts first entries only. [More paths](whole/ORIGINAL-WITNESSES.md) use static fields later.

Of 389 paths, 358 avoid static variables and unbound reads or writes. Of these, 125 across 38 reports touch a local or parameter with no field anywhere on the path. On the strict set the latter count is 34 across ten reports. Applying the compatibility and changed-start checks first leaves 21 field-free paths with no unbound access. Only two are strict, both in [FLINK-22966](nullable-return.md). The paths end on the accessor calls, short of the observed failure. Audit flags use patch information only after scoring.

## Matching both sides of a stack frame

[The old extractor](site-pairs.md) recognized adjacent lines beginning with optional whitespace and a Java frame marker. [The extended one](atlas/caller_lines.pl) also accepts two adjacent frames bearing the same month, day and clock prefix. A gap, changed prefix or intervening text breaks the pair. This is a textual comparison. It infers neither event order from a timestamp nor thread identity.

[The complete links](results/frame-links.tsv) retain both frame positions. Projecting the plain records to the previous schema reproduces every one of 3,657 observations. The new form adds 669 observations, 574 distinct tuples in the previous schema, from 18 additional reports. Coverage rises from 143 to 161 reports. All additions are outside the strict group. Its coverage stays at 33 of 60.

Of the 389 receiver paths, 42 end on an exact frame line in 24 reports. In 13, the last entry into the endpoint owner is an argument and the adjacent outer caller is known. In all 13, the source file stem at that argument differs from every observed outer caller. Do not remove these methods. This comparison checks one route, and the same method may affect a different invocation or the state it reads.

* **FLINK-26616** accounts for all eleven field-free, compatible, changed-start routes ending on a frame line or log call. All reach node 1576620 at [CommonTestUtils line 137](https://github.com/apache/flink/blob/eb69863412300eaf178db8cd45f7fe4accfa4aa1/flink-runtime/src/test/java/org/apache/flink/runtime/testutils/CommonTestUtils.java#L134-L169). The next callee agrees with the trace. Five routes start in SinkTestSuiteBase and six in SourceTestSuiteBase. The outer caller in the report is [AdaptiveSchedulerITCase line 268](https://github.com/apache/flink/blob/eb69863412300eaf178db8cd45f7fe4accfa4aa1/flink-tests/src/test/java/org/apache/flink/test/scheduling/AdaptiveSchedulerITCase.java#L260-L289). The [fix](https://github.com/apache/flink/commit/7d85b273ccdbd5a2242e05e5d645ea82280f5eea) removes the explicit deadline there too. Its test path fails the [production file rule](https://github.com/moleus/cpg_rca/blob/61aee5224dc357846c9017a79742b81e2ff782aa/research/rca-evidence/apache/build.py#L24-L37). The caller is present in the full graph, outside the 12 labels. The original callee column remains unchanged for reproducibility.
* **FLINK-24789 and FLINK-34272** account for the two remaining argument paths. Both carry a string literal into [checkState](https://github.com/apache/flink/blob/3d7ad08ea24cb632d0d3db6dc942bb052ab9b464/flink-core/src/main/java/org/apache/flink/util/Preconditions.java#L191-L194) and end at String.valueOf on the exception line. The logged callers are CheckpointsCleaner and MiniCluster. The proposed arguments come from AdaptiveScheduler and Executing respectively. This explains how reaching an error message can miss the predicate and its actual caller.
* Two other endpoints disagree with the **inner** callee name. In [FLINK-32049](https://github.com/apache/flink/blob/f89be70c2b00522ccde0c47f45c2236acdd4ad6d/flink-runtime/src/main/java/org/apache/flink/runtime/checkpoint/channel/ChannelStateWriteRequestExecutorImpl.java#L341) isRegistering supplies checkState's predicate. In [FLINK-34233](https://github.com/apache/flink/blob/71c9760322ea8002b7e1af8d93c604287bd098ca/flink-runtime/src/main/java/org/apache/flink/runtime/io/network/partition/hybrid/tiered/tier/memory/MemoryTierConsumerAgent.java#L103) getSubpartitionId supplies an argument to readBuffer. Both nested expressions can matter despite the name mismatch.
* **ZOOKEEPER-2307** illustrates a separate failure. The path from setCurrentEpoch at line 2102 reaches a log through the same instance field declaration. [Line 1057](https://github.com/apache/zookeeper/blob/20daae7d5fa934629e7825ed72e66ad76a94d6aa/zookeeper-server/src/main/java/org/apache/zookeeper/server/quorum/QuorumPeer.java#L1054-L1063) assigns the field again directly before the log. On a single thread without an intervening write, the logged value comes from that assignment. For concurrent executions a declaration ID cannot prove which write won. See the [separate ordering model](zookeeper-order.md).

## Scope of the test-label gap

For each distinct projected frame position, match its file stem, method name and line to the saved graph roots. Check changes anywhere within that method only if there is one matching declaration. Count an insertion strictly after a line inside the declaration and before the last line. Repeated positions in a method can count separately. Six reports with pending patch assessments retain empty change cells.

Among 265 assessed reports, 1,643 of 1,649 matching positions are unambiguous. A patch touches the enclosing method of 114. Of these, 105 correspond to a labelled declaration and nine to excluded test-tree positions across six reports. None of the latter six are strict. This check is limited to projected frames and saved roots. It provides no basis to relabel the cohort or credit extra hits.

## Does the line that starts the path change?

[Compare the removed line with additions](results/old-lines.csv) for the 58 compatible, assessed shortest receiver paths starting on an old edited line in 29 reports. Each diff is checked against its recorded hash. No entire line recurs byte for byte within its hunk. Two do after trimming outer whitespace. Across all additions in the same file the counts are three and six. Of the 51 starts with a checkable identifier on the removed line, 16 retain that identifier in the same hunk. This is a text check, so a retained name can still refer to another object.

Ten paths reach a logging sink. Five rely on a receiver step. The other five avoid recorded unbound accesses, control steps, receiver steps and unresolved calls.

* In ZOOKEEPER-1898 the call on 670 reappears on 643 after trimming whitespace. In ZOOKEEPER-2307 the two epoch assignments move from 2102 and 2108 to 2104 and 2110 unchanged. Movement can change write order. Retain all three candidates.
* In ZOOKEEPER-907 the constructor arguments including `sessionId` on line 456 survive the change to how the request owner is set. In FLINK-18242 the factory assignment changes. Only the former belongs to the strict set among these last two paths.

A traversable path from a changed line can carry an unchanged value. These tests cannot establish the value seen on a failing run. They make no exclusions from the ranking.

Run `perl atlas/old_lines.pl "$W/review-original/diffs" | cmp - results/old-lines.csv` and `prove atlas/data_paths.t` from the atlas directory.

## Replay

Run from the atlas directory. Use the same issue pages and zero-context diff cache as the [previous audit](witness-contact.md).

```sh
perl atlas/caller_lines.pl "$CACHE" | cmp - results/caller-lines.tsv
perl atlas/caller_lines.pl "$CACHE" --links | cmp - results/frame-links.tsv
perl atlas/frame_patches.pl "$DIFFS" | cmp - results/frame-patches.csv
prove atlas/first_exit.t atlas/witness_hunks.t atlas/checkpoints.t
```

The checkpoint tests reconstruct both exit tables and the endpoint comparison from published rows. The stack and patch replays verify the source hashes. Each exit table row keeps the original witness choice. The compatibility check resets at field loads and stores. The changed-start, field-free and observed filters have their own branch in the summary, independent of the local-or-parameter count.
