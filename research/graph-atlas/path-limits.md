# When a returned object causes an exception

**A data path can outlive a call without any static variable.** A method can pass a reference to its caller, mutate an object that another method reads later, or arrange for a later callback. The lifetime of the local name ends with the call. The reachable object and its contents can survive. An exception stack describes calls that were still active at the throw. It cannot list all earlier writers.

[The variable audit](variables.md) distinguishes local declarations, parameters, instance fields and static fields. [The independent field audit](results/field-summary.csv) finds at least one local upstream of a root in 49 of 60 strict original cases, a parameter in 59, an instance field in 49 and a static field in 21. These groups overlap. A changed method has a witness in only four. One changed instance writer is reached and zero changed static writers. A reachable field is a poor proxy for a causal edit.

## SQOOP-481

In the [parent producer](https://github.com/apache/sqoop/blob/4505205588a13460d1e1183dfebeec56d4f66511/src/java/org/apache/sqoop/manager/SqlManager.java#L187-L218), getColumnName supplies a map key. In the [consumer](https://github.com/apache/sqoop/blob/4505205588a13460d1e1183dfebeec56d4f66511/src/java/org/apache/sqoop/hive/TableDefWriter.java#L116-L174), a lookup by a requested name can return null. Unboxing then throws. The map producer has returned before the failure. The [fix](https://github.com/apache/sqoop/commit/5f888fefdd7d0ab93dfb8ceab38131c0346be35c) makes the missing key explicit. It does not repair the spelling of an input.

[Compiler witnesses](results/column-paths.csv) ending at the read on line 174 show which edges matter.

| Added dependencies | From the local map at 198 | From metadata at 210 |
|---|---:|---:|
| Receiver tracking alone | No path | No path |
| Abstract call to compatible implementation result | 10 edges | No path |
| Also connect a map mutation to a later use | 10 edges | 13 edges |

The longer witness runs from getColumnName to colName, put, the returned map, the concrete method result, an abstract call, columnTypes, get, colType and the unboxing read. This is a potential influence. A key mismatch is a missing association. No successful retrieval of the stored integer occurred in the failure.

The [probe](atlas/columns.py) takes the affected method bodies from both revisions. A [JDK cached row set and stand-ins](runtime/ColumnProbe.java.in) replace the database, options and Hive adapters. Across three fresh JVMs per revision the [48 outcomes](results/columns.csv) repeated exactly. With table and query paths combined, all four equal-key conditions passed on each revision. The eight mismatches threw NullPointerException at getCreateTableStmt line 174 before the patch and IllegalArgumentException at SqlTypeMap.get line 46 afterwards. Forcing a plain map restores the former behavior on both revisions. Forcing the validating map restores the latter on both. The supplier was absent from the caught stacks.

The [reported frame](https://issues.apache.org/jira/browse/SQOOP-481) names the earlier com.cloudera class at line 162. That file in the pinned parent is a short compatibility wrapper. This probe reproduces a mechanism with a different source location. It was designed after patch inspection. Its output earns no ranking credit and never enters the frozen features.

## Would requiring a graph path help?

The [313-report replay](results/receivers-development.csv) joins [reachability](results/virtual-past.csv) by issue. The same candidate policy retrieves a target in 281 cases. At least one changed method has a mapped expression in the selected Java files in 111 cases. The older [first-time ledger](results/through-seven.csv) used several different pools and retrieved at least one target in 267. The replay has 14 additional retrieved cases and loses none. All 313 partial compilations report diagnostics.

| Graph and allowed roots | Cases with a reachable target | Reached methods summed over cases | Baseline hits excluded by requiring a path | Optimistic Top-10 ceiling for promotion only |
|---|---:|---:|---:|---:|
| Ancestors | 24 | 5,544 | 77 | 101 |
| Receivers and mutations | 31 | 8,822 | 74 | 105 |
| Plus abstract dispatch | 31 | 9,890 | 74 | 105 |
| Plus collection mutations | 31 | 10,012 | 74 | 105 |
| Also any call or throw in a frame method | 44 | 16,388 | 72 | 116 |
| Also any call or throw in an anchor method | 47 | 18,109 | 69 | 116 |

For each row count issues with a positive eligible-target count. A baseline hit is a worst-tie upstream rank from 1 through 10. The last column counts the **union** of baseline hits and issues with a reachable eligible target. If only reached candidates can gain score, a baseline miss with no reached target cannot become a hit. This bound allows an oracle to choose promotions and never hurt an existing hit. Even 116 is short of the required 251. It is a bound for this family on the replay, with fixed candidates and roots. It says nothing about a method that changes the other scores, obtains new observations or searches more source files.

The [Java visitor](runtime/VirtualEdges.java) and [join](atlas/virtual.py) added 10,448 dispatch edges across 271 reports and 26,671 container edges across 298 reports in this replay. Neither step added any new case with a reachable target at the original roots. A wider root set may cover unrelated calls. Each selected file set is partial, the search stops at 24 edges, call context and object identity are approximate, and map keys are not distinguished. A same-declaration match alone cannot certify the same key or instance.

On the [original 271](results/virtual-original.csv) the corresponding counts are 31, 35, 35, 35, 44 and 46. On their 60 strict cases they are 4, 4, 4, 4, 7 and 7. These are diagnostic counts outside the selected anchor and stack methods. The searches retain the other candidates. Requiring a witness would discard correct answers. For individual paths see [original](results/virtual-original-paths.csv) and [historical](results/virtual-past-paths.csv).

## Independent data check

At [2278eeb](https://github.com/moleus/cpg_rca/tree/2278eebc5aca8bdf618cf2923423b9bb675e5b24/research/rca-evidence/advisor), all 108 paths changed since the [earlier comparison](results/eighth-lineage.csv) are under advisor. The hard catalogue still has Git blob b9fbc55763d6cdb2bfc4442fa5095aaaec11b8b1. The seven tables casebook, cv, evidence, reserve_rows, header_rows, follow_rows and name_audit contain the same 3,356 issue and repository pairs in ten repositories. Neither an issue key nor a repository overlaps the 200 eighth inputs. Additional measurements on the same reports cannot become a new independent test by changing the feature columns.

## Reproduction

Use the [portable cloud run](eighth-replay.md) for the new inputs. For full source replay use the original and historical input caches. The Sqoop probe needs the pinned repository mirror. The diagnostic ledgers can be checked without recompiling Apache.

```sh
python3 -Bm atlas.columns "$W"
python3 -Bm atlas.virtual_inputs "$W" original
python3 -Bm atlas.virtual_audit "$W" original
python3 -Bm atlas.virtual_inputs "$W" past
python3 -Bm atlas.virtual_audit "$W" past
python3 -Bm unittest atlas.test_virtual
```
