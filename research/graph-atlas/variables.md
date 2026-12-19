# Can an earlier writer be absent from the stack?

Yes. A later call can observe a field of the same instance. Locals can contribute through arguments, returns, stored references and captures. An unrelated local whose value never escapes cannot supply a later call. A stack recorded at failure has no history of methods that have returned. A source graph describes possible dependencies. The observed receiver, branch and values require separate evidence.

## What changed in the graph

The archived method network indexes writers by class and field name. Its backward slice follows local assignments temporarily and rejects field writers in other files in `old/scripts/slicegraph.py` line 98. On ZOOKEEPER-4843 it already linked checkLength to the constructor through a field and to readBuffer through an argument. Neither edge recorded a declaration, a field version or a runtime value.

The new [javac extractor](runtime/VariableGraph.java) records declarations, separate reads and writes, local definitions, argument positions, returns, operators, conditions and exceptions. It uses attributed Java symbols across the supplied files. It keeps field initializers, static blocks and explicit constructor chaining. [Reachability](atlas/variables.py) separates transfers that preserve a value from computations and possible effects. An operand of an arbitrary call may influence it. It need not survive into its result. A control dependency can decide whether a throw executes without contributing any bytes to its text.

### ZooKeeper — matched positions and arithmetic

On the [parent source](https://github.com/apache/zookeeper/blob/9df310a9df6e03ca24d7671f10e78fff7b618084/zookeeper-jute/src/main/java/org/apache/jute/BinaryInputArchive.java#L32-L52), [CodeQL](codeql/Variables.ql) reported [55 accesses](results/codeql-variables.csv) including 9 static, 18 instance, 14 parameter and 14 local. The javac overlay matched the positions, names, access directions and in-source declarations. One external symbol, StandardCharsets.UTF_8, has no source declaration in the slice. It is compared as external. CodeQL calls it static. Local declarations with initializers are counted as definitions in the overlay, outside this access count.

[The second query](codeql/Lengths.ql) tests selected calls and static reads against reads on seven lines. In [230 source, sink and scope combinations](results/variable-pairs.csv) both implementations returned the same [4 local and 20 global positive answers](results/codeql-lengths.csv). These are scoped reachability checks including repeated endpoints. Global in CodeQL means interprocedural analysis. It does not imply a static field. This single-class comparison cannot establish graph completeness.

* Lines 35 and 41 supply the limits. The second passes through a local and the minimum check. The [delegating constructor](https://github.com/apache/zookeeper/blob/9df310a9df6e03ca24d7671f10e78fff7b618084/zookeeper-jute/src/main/java/org/apache/jute/BinaryInputArchive.java#L77-L85) loads the static fields at 78. Parameters are copied into two instance fields at 83 and 84. The [comparison at 165](https://github.com/apache/zookeeper/blob/9df310a9df6e03ca24d7671f10e78fff7b618084/zookeeper-jute/src/main/java/org/apache/jute/BinaryInputArchive.java#L164-L168) controls the throw at 166.
* readInt at 96 returns into readBuffer at 123. Its local len reaches the argument at 127, the parameter at 164, the condition and the message. The two limits reach the throw through control only. See [paths](results/variable-dependence.csv), [nodes](results/variable-nodes.csv) and [edges](results/variable-edges.csv).
* [50 JVM conditions](results/numbers.csv) compare five property combinations, two revisions and five input modes. Each JVM series runs once unmodified and three times instrumented. The recorder observes integer local slots, fields and sums. With two 1 GiB limits the parent computed −2147483648 and rejected 16. Either large limit alone with the other set to 1024 succeeded. After class initialization, changing system properties left the static limits unchanged. Explicit constructor values could induce or prevent failure independently of those settings. The fix saturated the combined limit at 2147483647. The input is synthetic. The original issue has an unresolved logging anchor and an exposed checkLength frame. No independent ranking credit is assigned.

### Flink — a counter survives an earlier exception

[FLINK-10482](https://issues.apache.org/jira/browse/FLINK-10482) belongs to the original off-stack study. The [parent](https://github.com/apache/flink/blob/64f6d0b06f974649c21f10cd4bf97a6a9d742aa6/flink-runtime/src/main/java/org/apache/flink/runtime/checkpoint/CheckpointStatsCounts.java#L149-L182) decrements the same field on completion and failure before checking for underflow. The [path](results/counts-paths.csv) crosses createSnapshot, a constructor argument and Preconditions.checkArgument. Its exception message contains no integer. Both changing methods are absent from the later stack.

The [probe](runtime/CountProbe.java) catches the earlier state exception and continues. It uses the two original Java classes with logging and annotation stubs. It starts zero, one or two checkpoints, applies every completion or failure string through length three and snapshots either the writer or a fresh object. Three JVMs agreed on each revision. Of [90 conditions per revision](results/counts.csv), 34 on the parent reproduced the reported text and the first three frames at lines 139, 72 and 177. All 34 had an underflow on the object read. No separate-object control failed. No fixed condition threw at snapshot. The fix still counts surplus terminal notifications in this isolated experiment. The [patch](https://github.com/apache/flink/commit/114cb2cabe5a2c236f02089675a57ec44bb1e4bd) also changes JobMaster scheduling. This experiment does not identify which events took place on the reporter's cluster.

### Felix — stored reference versus copy

In FELIX-6386 the [constructor parameter](results/variable-state.csv) reached the later writeObject read through an instance field. The fixed version calls getPrivateCopyOf. In the [observed writer runs](results/observed-paths.csv) the object handed to serialization was the original in six of six parent trials and zero of six fixed trials. The declaration graph also permits readObject to populate this field. That writer was absent from the fresh-object trials. The alias count concerns the original input in those trials, including rows showing alternative paths.

## Original 271 reports

The [audit](results/variable-audit.csv) uses the original v2 scopes. A root is a log-like call anywhere in one of the first six matched methods or a matched Java stack-line expression in the first ten frame methods. The specific log call can be ambiguous. A witness requires an upstream expression in a changed method outside these root methods within 24 edges. The criterion includes possible effects. It differs from both an actual execution and the ranking metric.

| Files supplied | Reports | Roots | Any target mapped | Upstream target | Via changed instance write | Via changed static write |
|---|---:|---:|---:|---:|---:|---:|
| Logs and stack | 271 | 185 | 105 | 29 | 15 | 0 |
| Plus files from v2 project-held-out Top 10 | 271 | 185 | 155 | 39 | 17 | 0 |
| Logs and stack plus patch files, diagnostic | 271 | 185 | 271 | 46 | 21 | 0 |
| Logs and stack, strict | 60 | 60 | 10 | 4 | 1 | 0 |
| Plus v2 files, strict | 60 | 60 | 28 | 10 | 2 | 0 |
| Plus patch files, strict diagnostic | 60 | 60 | 60 | 12 | 1 | 0 |

[Summary](results/variable-summary.csv) counts reports having at least one of each feature. On the strict slice expanded by v2, 50 have a local upstream, 59 a parameter, 50 an instance field and 21 a static field. Only 10 have a path to any changed method. Seven cross files. With control removed, nine remain. With only computations and value transfers, five remain. Zero static target writes here does not exclude static causes. Labels cover changed methods and can omit initializers entirely. The diagnostic file sets do not contain each other.

Every nonempty partial-project invocation reported compiler diagnostics under the empty dependency classpath. Missing libraries, unresolved dispatch, closures, arrays, loops, implicit exceptions and omitted files limit coverage. The graph joins fields by declaration across all instances and times. It merges call sites and has no general feasibility proof. Straight-line local overwrites and simple if joins are modelled. The two-object regression explicitly records a false path. No missing edge or speculative path is used to delete a candidate.

The [witness ledger](results/variable-witnesses.csv) shows why even a long path can mislead. In [FLINK-3410](https://github.com/apache/flink/blob/77c1deedd859fed99970e27a6885856275ae23a9/flink-core/src/main/java/org/apache/flink/api/common/ExecutionConfig.java#L281-L294) the delay setter can feed the restart logger through two objects. The path through fixedDelayRestart requires a positive retry count. It cannot explain the zero-retry branch targeted by the fix. Reachability alone cannot substantiate the claim that most off-stack failures are caused by earlier field writes.

## Replay

From this directory use the pinned JDK, Python environment, parent mirrors, issue cache and CodeQL database in [remote replay](remote-replay.md). Repeat its query loop with `Variables Lengths`. Use the FELIX-6386 replay in [the ownership study](carriers-protocol.md) for the Config sources. The archive scripts use W as a disposable cache.

```sh
python3 -Bm atlas.numbers "$W"
python3 -Bm atlas.variable_report "$W"
python3 -Bm atlas.persist "$W"
python3 -Bm atlas.observe "$W"
python3 -Bm atlas.variable_state "$W"
python3 -Bm atlas.counts "$W"
for mode in blind ranked assisted; do python3 -Bm atlas.variable_inputs "$W" "$mode"; done
python3 -Bm atlas.variable_audit "$W"
python3 -Bm unittest atlas.test_variables
```

The audit consumes the remote and producer caches and the published v2 predictions. Do not mix revisions in the cache. Use a fresh directory when changing the input snapshot. Replaying all audit tables and JVM probes with the saved CodeQL decodes produced identical CSVs.
