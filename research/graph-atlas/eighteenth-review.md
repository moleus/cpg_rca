# Two hits in four new remote failures

[Registration](eighteenth-inputs.md) · [Coverage](whole/results/eighteenth/stages.csv) · [Per-report ranks](whole/results/eighteenth/evaluation/cases.csv) · [Edits](results/eighteenth-edits.csv) · [Roles](results/eighteenth-roles.csv) · [Reserved projects](next-projects.md)

## Result

The [locked policy](https://github.com/moleus/cpg_rca/commit/f952bcabc49653a6db452d4bd30ef119bc1a0552) preceded the [35 pairs](https://github.com/moleus/cpg_rca/commit/700ef58a6082bbbfb0ce2a7d9ba24815edbbbde9). [Eligibility and full inventories](https://github.com/moleus/cpg_rca/commit/8d4532df230d6b7b79a76a2e1e49ed3a473818b5) preceded the [36 score receipts](https://github.com/moleus/cpg_rca/commit/9e76e164b378e63acad34e67b823507852151c1a). The [edit comparison](https://github.com/moleus/cpg_rca/commit/485bfe3305b3dd7c325fe8d4ca7990a8e09ba598) came last. Each arm scores every candidate and uses the worst position in a tie.

| Remote report | Edited methods in early retrieval | Full pool | Initial | Union | Isolated, primary | Two |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| ACE-307 | 1/1 | 4,151 | 10 | 9 | 9 | 10 |
| FOP-3129 | 1/1 | 20,471 | 17 | 6 | 6 | 6 |
| TUSCANY-1939 | 2/5 | 14,145 | 13 | 13 | 13 | 20 |
| TUSCANY-2229 | 1/1 | 20,389 | 314 | 234 | 234 | 234 |

The initial order hits one report. Each of the other eight orders hits two. Removing support edits leaves those counts unchanged. The isolated rule selected no methods. Its score digests are identical to the union on every report. The broad rule promoted nine methods on two reports and hurt both ranks. Neither rule improved Top 10. We need four hits to reach 80% in this small group.

All four qualify for the unique and outside-frame-file checks. [The other 11 project selections](whole/results/eighteenth/families.csv) contribute seven snapshots and zero primary reports. Their recall is undefined. Two of the four cases belong to Tuscany. The primary result measures this narrow selection of incidents with a matched observation. It cannot characterize all 35 reports or support generalization across projects.

## Where the graph loses information

| Per pre-fix revision, counted once | All 35 | Four primary |
| --- | ---: | ---: |
| Java paths submitted and parsed | 59,708 | 9,452 |
| Syntax diagnostics | 599 | 4 |
| Methods in graph and pool | 423,428 | 59,156 |
| Methods bound to symbols | 410,243 | 56,722 |
| Graph nodes | 8,660,401 | 1,111,522 |
| Graph edges | 12,506,134 | 1,606,203 |
| Local / parameter declarations in graph | 429,434 / 443,948 | 56,403 / 54,958 |
| Instance / static field declarations in graph | 111,639 / 61,313 | 15,664 / 8,897 |
| Unbound variable accesses | 111,670 | 15,998 |
| Calls with uncertain targets | 318,409 | 36,850 |
| Unvisited call sites | 0 | 0 |
| Edited methods retrieved early | 78/129 | 5/8 |
| Edited methods declared / with expressions / mapped | 129 / 128 / 129 | 8 / 8 / 8 |
| Bounded values / with receivers | 19 / 20 | 0 / 0 |
| Unbounded values / with receivers | 23 / 23 | 1 / 1 |
| Edited methods surviving hard selection | 2 | 0 |

The two [graph views](whole/results/eighteenth/streams.csv) differ in observation inputs. Their topology, source manifests and variable counts match across every pair. All Java files were processed, including tests and examples. A file can parse with diagnostics. Visiting a call does not imply a known target.

The earlier pool has 4,853 candidates on the four cases. Full enumeration admits another 54,303. There are no unmatched candidates left in these four pools. The hard filter would retain 16, 150, 7 and 0 candidates respectively, losing every edit. A mixed caller/callee search reaches six edits across all four cases. A route that turns around at a shared caller or callee is insufficient evidence of value transfer. Keep the entire pool and record missing evidence explicitly.

## Source review after scoring

The [checks](atlas/eighteenth_source.t) verify 36 Git blobs against pinned trees. The classifications are patch interpretations. No execution of the reported deployment is available.

**[ACE-307](https://issues.apache.org/jira/browse/ACE-307)** crosses an HTTP boundary. The log shows a client receiving HTTP 400. [The servlet](https://github.com/apache/ace/commit/22fdf5f056d8757764302e7a406154e9ffea151f) had mapped an I/O failure to an invalid request and discarded its cause. The change reports an internal failure on delivery, preserves the cause and handles invalid arguments separately. This changes observable behavior. Finding the status translation does not identify which repository resource was stale. The HTTP response is a link to seek across services.

**[FOP-3129](https://issues.apache.org/jira/browse/FOP-3129)** reports a missing glyph. [The patch](https://github.com/apache/xmlgraphics-fop/commit/6696559fc657aa3d83b868c337ced59e6a44ca7b) gives both branches of a symbol font map the same secondary mapping. The new regression test expects both U+F020 and U+0020 to refer to the same glyph. Only one branch had produced the lower index. A candidate writer is 53 steps away in the unrestricted value graph. The [component ranks](whole/results/eighteenth/evaluation/components.csv) are 125, 1 and 13. In the [second component](whole/results/eighteenth/evaluation/mass-features.csv) the largest positive difference from its runner-up comes from method span, approximately +0.577. Bounded value reach favors the runner-up by approximately 0.449. Both have unbounded reach. This gain cannot be attributed to data flow alone.

**[TUSCANY-1939](https://issues.apache.org/jira/browse/TUSCANY-1939)** concerns a Java business exception in a web service. [The change](https://github.com/apache/tuscany-sca-2.x/commit/3b5d845490c946a0e74c4941cf7558eefc8ac11c) fixes the logical fault type, reconstructs the exception with its message and adapts transformer APIs. Three adapter edits missed initial retrieval. The first two behavior edits rank 13 and 268 in the primary order. The latter is 21 steps away only when starting from all expressions in the observed frame methods among the six path columns audited here. A major part of the solution consists of **new** exception classes and two service registration changes. No ranking of old declarations can name a class introduced by the fix. For this class of fault, collect provider selection, serialized type and registered source/target pair. Avoid claiming that an arbitrary path through an adapter identifies the active binding.

**[TUSCANY-2229](https://issues.apache.org/jira/browse/TUSCANY-2229)** contains four warnings and no stack frames. The [warning site](https://github.com/apache/tuscany-sca-2.x/blob/a45e5289ae26795e58d501cfeee7176b23adef79/modules/assembly/src/main/java/org/apache/tuscany/sca/assembly/builder/impl/BaseConfigurationBuilderImpl.java#L332-L397) is method 4845. It reads implementation properties, copies schema metadata and warns if both the element and the type remain absent. The [earlier producer](https://github.com/apache/tuscany-sca-2.x/blob/a45e5289ae26795e58d501cfeee7176b23adef79/modules/implementation-java/src/main/java/org/apache/tuscany/sca/implementation/java/introspect/impl/HeuristicPojoProcessor.java#L145-L227) skips annotated setters before saving their names. The field pass can add a property of the same name through a collection returned by a getter. [The fix](https://github.com/apache/tuscany-sca-2.x/commit/757c0140481bbfca342a9fa37cab7fb6ed046115) remembers the names in a local set shared between passes. A skipped insertion leaves no write to traverse. A useful search must also consider a missing update in an alternative branch.

The [anonymous monitor](https://github.com/apache/tuscany-sca-2.x/blob/a45e5289ae26795e58d501cfeee7176b23adef79/modules/assembly/src/main/java/org/apache/tuscany/sca/assembly/builder/impl/CompositeBuilderImpl.java#L91-L114) corresponding to the reported logger name is commented out in the parent. There is a live warning at the matching text. The exact deployed revision and object identity remain unknown. A potential cross-method link through the same collection API is a hypothesis to test, with competing writers retained.

## Replay

Run the following from the atlas directory. For the source check point EIGHTEENTH_INPUTS at a directory with bare Git mirrors named after the three repositories with a `.git` suffix. Alternatively keep the selected blobs under `review/<object id>` next to filtered mirrors with commit and tree objects. The check hashes raw bytes before inspecting the lines.

```sh
F=whole/results/eighteenth
shasum -a 256 -c results/eighteenth-lock.sha256
shasum -a 256 -c "$F/engine.sha256"
perl atlas/ninth_gate.pl --eighteenth "$F" prior all | cmp - "$F/eighteenth-gate.csv"
perl atlas/recent_stages.pl eighteenth | cmp - "$F/stages.csv"
perl atlas/seventeenth_edits.pl eighteenth | cmp - results/eighteenth-edits.csv
prove atlas/eighteenth_review.t atlas/eighteenth_source.t
```
