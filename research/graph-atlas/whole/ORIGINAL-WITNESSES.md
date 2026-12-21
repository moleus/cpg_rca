# Which variables connect edited methods to observations?

[Historical full roots](FULL-ROOTS.md) · [Cloud runner](../atlas/original_witness.py) · [Compiler observer](OriginalWitness.java) · [Controls](results/original-witness/controls.csv)

**A static declaration occurs on 16 of 389 chosen off-root receiver witnesses. A simple route through a write and read of the same static field exists for 171 edits. Of those 171 selected simple routes, 164 pair an argument with a return to a different invocation.** Neither the ordinary shortest path nor the existence of an alternative proves that a field conveyed a wrong value at runtime.

[Summary by reports and edits](results/original-witness/summary.csv) · [Path warnings](results/original-witness/risks.csv) · [Named variables](results/original-witness/variables.csv.gz) · [Field alternatives](results/original-witness/fields.csv.gz) · [Offline verification](../atlas/verify_original_witness.py)

## Full replay

Completed all 231 Flink and 40 ZooKeeper parents. The unfiltered run verified 271 graph digests, 2,798 active method roles, all 972 labels and their eleven historical distances. The 1,944 ordinary search records and 3,888 field comparisons retain failures. Across the five rules there are 9,720 checks, 44,131 node occurrences and 12,795 route–declaration pairs. The latter count includes repeated symbols across rules and versions. All rows from the four-report pilot and both [strict subsets](#strict-checkpoint) agree with their full-run counterparts. This is a retrospective graph diagnostic. No label, ranking or baseline was refitted.

Out of 972 edited methods, 122 in 92 reports are already log or frame methods. Positive internal distances exist for 117 of those with values and 120 with receiver. The remaining 850 edits are evaluated separately. Values reaches 366 in 113 reports, receiver 389 in 120 reports. Of the 484 and 461 respective misses, 18 and 80 have routes beyond 24 edges in the historical unlimited search. The field-specific experiment stops at 24. A report with several edits can have both hits and misses.

### Which variables are on the chosen shortest path?

Entries count **reports / edits** with the property. Denominators are the positive off-root witnesses in the first row. The same edit can contribute to multiple properties. A declaration requires its graph node. A reference also counts a bound read or write with that declaration ID.

| Property | Values | Receiver |
|---|---:|---:|
| Reached | 113 / 366 | 120 / 389 |
| Local declaration | 20 / 30 | 27 / 35 |
| Local including references | 44 / 85 | 51 / 97 |
| Parameter declaration or reference | 93 / 305 | 98 / 317 |
| Instance declaration | 82 / 204 | 87 / 223 |
| Instance including references | 84 / 216 | 89 / 236 |
| Static declaration | 4 / 15 | 4 / 16 |
| Static including references | 16 / 29 | 16 / 30 |
| Argument to parameter | 93 / 305 | 98 / 317 |
| Return to call | 89 / 283 | 91 / 284 |
| Both argument and return | 73 / 246 | 75 / 246 |
| At least one declaration, none static | 102 / 326 | 108 / 347 |
| Bound variable, no static reference or declaration | 100 / 321 | 106 / 343 |
| Bound variable via access only | 8 / 9 | 9 / 10 |
| Unresolved receiver | 0 / 0 | 8 / 12 |
| Different call sites | 66 / 219 | 63 / 215 |
| Unbound access | 0 / 0 | 1 / 1 |
| Any warning | 66 / 219 | 67 / 221 |

In receiver, 347/389 (89.2%) traverse a declaration without a static declaration. Requiring at least one bound variable and excluding even static reads gives 343/389 (88.2%). The corresponding values proportions are 326/366 (89.1%) and 321/366 (87.7%). There are 14 additional read-only static contacts in each mode. Of the 16 chosen receiver transfers through static declarations, 13 come from FLINK-25941. Only three of the other 119 reached reports contain such a witness. Counts are descriptive and the observations are clustered.

### How many paths depend on questionable transitions?

The [pairing check](#call-pair-audit) and unbound-access checks flag 219/366 (59.8%) values and 221/389 (56.8%) receiver witnesses. The latter includes 12 unresolved receiver witnesses (3.1%). Warning counts overlap. A broader screen adding any uncertain call target, even the final observation, flags 253/366 and 259/389. A call to an identified external method alone is not an unresolved receiver. No parallel argument ambiguity was observed on these ordinary witnesses. For a route to pass the narrower screen and contain a bound variable without any static contact, the counts fall to 125/366 and 146/389. These screens apply to the exported witness only.

### Existence within the same depth budget

Each column partitions the **850 off-root edits**. A transfer requires both access IDs to point to one field declaration. A simple path has no repeated graph node.

| Disjoint outcome | Values static | Receiver static | Values instance | Receiver instance |
|---|---:|---:|---:|---:|
| No ordinary path in budget | 484 | 461 | 484 | 461 |
| Ordinary path, no such transfer walk | 210 | 196 | 28 | 22 |
| Transfer requires repetition | 27 | 22 | 0 | 0 |
| Simple transfer, ordinary witness bypasses it | 114 | 155 | 134 | 144 |
| Transfer on the ordinary witness | 15 | 16 | 204 | 223 |

| Existence or diagnostic | Values static | Receiver static | Values instance | Receiver instance |
|---|---:|---:|---:|---:|
| Any walk, reports / edits | 50 / 156 | 61 / 193 | 104 / 338 | 112 / 367 |
| First such walk repeats a node | 18 / 42 | 18 / 41 | 4 / 8 | 1 / 1 |
| Simple replacement found for a repeated walk | 10 / 15 | 12 / 19 | 4 / 8 | 1 / 1 |
| Simple transfer path | 43 / 129 | 56 / 171 | 104 / 338 | 112 / 367 |
| Selected simple transfer without a warning | 2 / 2 | 3 / 7 | 53 / 114 | 59 / 152 |

One receiver alternative ties the ordinary witness. FLINK-25847 method 32749 reaches an observation in 19 steps either way. The ordinary route omits a static transfer. The alternative uses SAVEPOINT_IGNORE_UNCLAIMED_STATE and carries a warning. The other 176 extra static walks are longer than their ordinary witnesses.

Among selected simple static witnesses, 127/129 in values and 164/171 in receiver have a mismatched call pair. The seven unflagged receiver witnesses belong to FLINK-17822 (five), ZOOKEEPER-1513 and ZOOKEEPER-1864 (one each). For instance fields, the warning counts are 224/338 and 215/367. No search here forces all call sites to balance. An unflagged path could exist even for a flagged witness. Instance transfers still share a declaration across potentially distinct objects.

### Variable census

The same 2,331,018 Java file occurrences and 20,721,952 methods yielded 55,910,317 parsed variable declarations. The graph maps 55,704,499 (99.63%). All 205,818 remaining parsed declarations lack an indexed variable element. None has multiple elements or an indexed element without a graph node. There are also 114,385 parameter nodes outside the one-to-one syntax matches.

| Syntactic group | Parsed | Mapped | Unbound | Missing | Ambiguous |
|---|---:|---:|---:|---:|---:|
| Local | 23,240,105 | 23,152,407 | 87,698 | 0 | 0 |
| Parameter | 23,494,347 | 23,403,150 | 91,197 | 0 | 0 |
| Field | 9,175,865 | 9,148,942 | 26,923 | 0 | 0 |

| Assigned kind | Mapped declarations | Extra nodes | Reads | Writes |
|---|---:|---:|---:|---:|
| Local | 23,152,407 | 0 | 57,111,587 | 3,704,186 |
| Parameter | 23,403,150 | 114,385 | 32,654,511 | 169,384 |
| Instance | 5,768,076 | 0 | 23,488,939 | 7,842,450 |
| Static | 3,380,866 | 0 | 12,382,811 | 3,450,610 |
| No declaration ID | — | — | 4,260,221 | 99,960 |

As in variable_census, the static/instance split requires a bound field. No guessed split of the 26,923 unbound fields is used. Reads and writes count explicit access nodes, including initializers represented as writes. The 140,804,478 bound and 4,360,181 unbound accesses cannot establish coverage of references omitted by attribution, much less the completeness of runtime logs. See [per-version counts](results/original-witness/cases.csv) and [all three cohort totals](results/original-witness/census.csv).

## Paired diagnostic

Hold the [published full inputs and eleven distances](https://github.com/moleus/cpg_rca/tree/3592b5df44fc9145f2cae28e6c9db45756ea68a9/research/graph-atlas/whole/results/full-roots) fixed. Count report–method pairs, including occurrences in different versions. Keep three nested denominators, all 271 reports (972 edits), strict 60 (246), and the 55 without a direct method contact in the trace audit (237). The last group can still contain stack traces and newly matched log methods. Separate the 122 edits that are already input methods from the 850 outside. A positive expression distance inside an input method remains visible in the tables but earns no off-root credit.

For each parent, require the original full-replay checkpoint fingerprint, source manifest and every Java blob, input list, method roles, compiler graph digest, inventory, pool statistics and all edited-method distances to agree. The historical classifier and compiler run on every Java file, including tests. No project build, execution, annotation processing, dependencies or file and method budgets. The optional logInfo change is absent. The only post-search selection is which paths to write. A label never determines reachability.

Use the [VariableCoverage census](VARIABLES.md) before and after attribution. Distinguish declaration nodes on a path from references with a declaration ID. A local write can flow directly into a read via use. Such a segment may omit the declaration node. Count actual argument-to-parameter and result-to-call edges separately from a generic operand edge. Flag unresolved receiver edges separately from uncertain call targets and unbound accesses. None of these diagnostics certifies feasibility.

## One witness and an existence test

For values and receiver, preserve the original positive-distance witness chosen by the sorted multi-source BFS. Check its first node against the compiler's method record. Edges in the exported route run from an edited expression to an observation. Neither traversal uses voidReceiver or indexedBuffer. Values also excludes receiver and unresolvedReceiver. Both have a 24-edge horizon. Every path ends at a recognized logging call or at a call or throw in a frame method. A starting method in the input does not guarantee a root expression there.

Separately search for a contiguous **write → field declaration → read**, once for static and once for instance fields. Both accesses must reference the very same positive declaration node ID in this version. Searching in reverse, the three BFS states are before a match, just after a matching load, and after its corresponding store. Retain the option of ignoring an earlier match. State changes use the original edges and consume the same depth budget. A shortest accepted walk proves existence within that budget, even if the ordinary shortest path bypasses the field. A miss does not exclude longer walks or edges absent from the model.

A walk can visit the same original node in different states. For a repeated node, every simple path must omit at least one of the two product states. Branch on both exclusions, rerun bounded BFS and retain the shortest simple witness. Each branch forbids another state. Prune only when no shorter answer is possible. Simplicity refers to node IDs. Recurring methods, mismatched call sites, overwritten fields, object identity, order, thread and request membership remain separate issues. A field in an anonymous or nested class still has its own declaration.

### Controls

Ten Java fixtures are parsed and attributed only, each in both modes. The positive static and instance examples take six edges. Shadowing either field with a local and writing a different class's same-named static field give no route. A four-edge shortest witness can bypass a seven-edge static route. One fixture has a 12-edge static walk with no simple witness. Another has a 12-edge cyclic walk and a 19-edge simple alternative. A 24-edge route succeeds and 25 fails. An initial cycle fixture passed source() as an argument and accidentally provided an operand shortcut. The final fixture places the source inside the shared callee so that the repeated node is required.

A second [forward enumerator](../atlas/test_original_witness.py) starts at edited expressions in tiny graph dumps. It tries every allowed walk up to 24 edges and examines completed node sequences for the same declaration ID. This implementation uses neither product states nor reverse search. It agrees on [520 distances](results/original-witness/oracle.csv), including absences, for 52 programs, two modes and five rules. The two-field controls exercise both transfer orders. Other cases include unresolved receivers, a return to a different invocation, and a local use that bypasses the declaration.

## Reproduction on the cloud host

Prepare O as in the [full-root replay](FULL-ROOTS.md#reproduction-in-the-cloud), including full-roots, full-replay with its original classes and both Git mirrors. Use the same JDK 21.0.13 and Python 3.13.5. Run in research/graph-atlas with Git history for [the historical compiler](https://github.com/moleus/cpg_rca/commit/fe1290845ba0f04d8c3078d90365deb353613efa). Choose a fresh scratch directory F outside O and the checkout. Use absolute paths.

```sh
export PYTHONHASHSEED=0 ATLAS="$PWD" PYTHONPATH="$PWD${PYTHONPATH:+:$PYTHONPATH}"
unset WHOLE_PLACEBO WHOLE_SWAP ATLAS_ORDER_ALL
python -Bm atlas.original_witness "$O" "$F" build
python -Bm atlas.test_original_witness "$O" "$F"
python -Bm atlas.original_witness "$O" "$F" run --group pilot
python -Bm atlas.original_witness "$O" "$F" tables --group pilot
python -Bm atlas.original_witness "$O" "$F" run
python -Bm atlas.original_witness "$O" "$F" tables
```

The two pilot commands are optional. For the parallel cloud run replace the unrestricted run command with three disjoint runs, using `--lane 1 --heap 5520`, `--lane 2 --heap 4660` and `--lane 3 --heap 3580`. Lanes prioritize strict reports. Checkpoint writes are atomic. Resuming verifies the historical fingerprint, observer build, inputs and stored payload. An unexpected mismatch stops the run. Use `tables --group strict` for the intermediate subset. Final tables go under F/all, tests under F. The [table code](../atlas/original_witness_tables.py) reads only compact checkpoints. It never needs a full graph dump for a repository.

## Pilot and two different call sites

The first four parents reproduce all eight edited methods, 29,027 file occurrences and 257,694 methods. Four edits have a direct role. FLINK-9842 has two off-root edits with receiver distance five. For method ID 33630, a write to executor at JobSubmitHandler.java line 73 goes through instance declaration 720528 at line 64 to a read at line 127. The value is an operand to supplyAsync. A result returns to loadJobGraph at line 96.

For this same edit a simple static route costs 13 edges. For the other edit (27928) it costs 19. Both pass through the static field contextEnvironmentFactory in ExecutionEnvironment.java. Node 315922 stores to declaration 315124 and node 315814 reads it. However both routes first enter checkNotNull from a different invocation than the one receiving its result at line 1250. Even the five-edge ordinary witness for 27928 passes an argument at site 620972 of Tuple2.of and returns to 7475. A single invocation cannot realize that pairing. The ID check establishes field identity while leaving this other source of error visible.

### Reusing the first cloud checkpoints

This run started from the [pilot code](https://github.com/moleus/cpg_rca/commit/5a2cbd891abd8c24e5ec823920b324a7edcaa188). A concurrent update extended the entry-point guard of variable_census.py for a new dataset. The guard does not run on import. The seven original pilot tables reproduced byte for byte with the frozen package. A clean rebuild from the updated branch reproduced all 28 compiler class files, the key list and both control tables byte for byte.

The reader accepts a current fingerprint or the specific original pilot fingerprint recomputed from those two pinned Python files and the current observer and class files. Every older checkpoint must still pass the current root and target comparisons. Run the normal commands for new builds. No archived graph or checkpoint is rewritten.

### Nested root declarations

An initial exact-key check stopped on ZOOKEEPER-1900. Replaying all thirteen remaining ZooKeeper parents exposed the same issue in ZOOKEEPER-483. In the first, QuorumPeer.run at lines 855–1016 contains another run at 912–924. In the second, SyncRequestProcessor.run at lines 81–135 contains a run at 112–118. Each nested method is an exact frame key. The historical Whole.Key.contains also gives it the outer logging role because the file and name agree and its start falls within the span. The graph digests were correct.

The corrected validator first requires the same exact set of input methods, then independently computes the union of roles using the compiler's containment rule. The root table shows both input_role and effective role. A nested-method fixture confirms that the inner method acquires both roles while an identically named method outside the span stays inactive. All 653 strict roots agreed with the original exact-key check. No label, edge or distance was changed.

For a lightweight check after downloading the tables, run `python -B atlas/verify_original_witness.py` from research/graph-atlas. The [offline reader](../atlas/verify_original_witness.py) checks historical labels and distances, declaration counts, identity within each version, witness lengths, field transfers and summary denominators. In separate copies of the pilot it rejected a changed write declaration, an omitted final step and an incorrect start owner. It cannot verify the absence of an unreported path without recomputing the graph.

## Strict checkpoint

All 60 reports, 246 edited methods and 492 mode-specific rows verified. Seven edits are direct roots. The trace-free label below always means **no prior edited-method contact in the trace audit**, not absence of frames. It includes 55 reports with 237 edits, one now a direct log root. Every count below is reports / edits outside the input methods. One report can have several edits and several kinds of path.

| Witness property | Strict values | Strict receiver | Trace-free values | Trace-free receiver |
|---|---:|---:|---:|---:|
| Reached | 38 / 122 | 41 / 129 | 37 / 120 | 40 / 127 |
| Local declaration | 6 / 8 | 11 / 14 | 6 / 8 | 11 / 14 |
| Parameter declaration | 35 / 110 | 39 / 117 | 34 / 109 | 38 / 116 |
| Instance declaration | 30 / 76 | 33 / 83 | 29 / 75 | 32 / 82 |
| Static declaration | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| Argument | 35 / 110 | 39 / 117 | 34 / 109 | 38 / 116 |
| Return | 27 / 101 | 29 / 104 | 26 / 99 | 28 / 102 |
| At least one declaration, none static | 37 / 116 | 40 / 123 | 36 / 114 | 39 / 121 |
| Bound variable, no static reference or declaration | 35 / 112 | 38 / 119 | 34 / 110 | 37 / 117 |
| Unresolved receiver | 0 / 0 | 3 / 3 | 0 / 0 | 3 / 3 |
| Different call sites | 23 / 88 | 23 / 88 | 22 / 87 | 22 / 87 |
| Any warning | 23 / 88 | 24 / 89 | 22 / 87 | 23 / 88 |
| Any static transfer walk | 17 / 62 | 20 / 67 | 16 / 60 | 19 / 65 |
| Simple static transfer path | 15 / 50 | 17 / 54 | 14 / 48 | 16 / 52 |
| Static walks only with repetition | 3 / 12 | 4 / 13 | 3 / 12 | 4 / 13 |
| Any instance transfer walk | 38 / 119 | 41 / 126 | 37 / 117 | 40 / 124 |
| Simple instance transfer path | 38 / 119 | 41 / 126 | 37 / 117 | 40 / 124 |

The strict receiver search illustrates three distinct questions. Eight shortest witnesses have a bound static read but no corresponding write on the route. None traverses the static declaration. Yet 67 edits admit a static transfer within 24 edges. The shortest such walk repeats a node in 18, and searching again finds a simple alternative in five of those 18. Every one of the 54 selected simple static witnesses contains a different call site on return. **This does not rule out a different, call-consistent witness.** The 23 transfers through DeploymentOptions.ATTACHED in this subset all come from one report. Repeated edits within reports cannot be counted as independent replications.

On the ordinary shortest paths, unresolved receivers alone affect 3/129 (2.3%) strict receiver witnesses. The broader warning affects 89/129 (69.0%). For values this is 88/122 (72.1%). The corresponding trace-free counts are 88/127 and 87/120. The warning captures at least one unresolved receiver, unbound read/write, different paired call sites or ambiguous pairing. Callers with an unknown callee are counted separately, including at the observation itself.

### Call-pair audit

Scan from edit to observation, push the originating invocation ID of each argument edge and pop at a return. Compare the popped ID to the call receiving the return, retaining multiplicity for parallel arcs. Reset at store and load, since transfer via shared state may cross activations. Unpaired calls at either boundary remain open. This checks only the paired part of the selected route. Even a route with no warning can be infeasible. A second implementation scans backwards from returns. Its first comparison ordered nested pairs by argument rather than return position. Sorting by return offset reproduces every serialized pair without changing a route or counter.

### Using the data

* [Cases](results/original-witness/cases.csv) and [totals](results/original-witness/census.csv) reconcile syntax with nodes and access counts. [Root methods](results/original-witness/roots.csv.gz) include log, frame and joint roles.
* [Paths](results/original-witness/paths.csv.gz) has one row per issue, edited method and mode. Status records direct_root even if there is a positive path within that method. A distance of −1 means no positive witness in the budget. The unlimited column is the historical unrestricted distance.
* [Fields](results/original-witness/fields.csv.gz) separates a chosen transfer, any walk and a simple path for each kind. Cycle IDs identify repeated nodes of the selected walk. Use cyclic_only for a proved absence of a simple witness within the bound.
* [Steps](results/original-witness/steps.csv.gz), [variables](results/original-witness/variables.csv.gz) and [checks](results/original-witness/checks.csv.gz) join on issue, method_id, mode and rule. Use step for the order. The edge leads to the next node. The argument_site column holds the call node ID. State 1 marks the tested field declaration. Variable IDs have meaning only within a single version. Variables count distinct IDs, retaining declarations reached only through a reference. A zero declaration ID marks an unbound access.
* [Summary](results/original-witness/summary.csv) separates all, off-root and direct edits. Shares condition on reached reports or edits within that scope. [Risk counts](results/original-witness/risks.csv) use the positive witnesses for each rule as their own denominator. Static and instance refer to walks there. The simple suffix requires no repeated node. Counts for different conditions overlap.

## Two field routes outside the strict group

**FLINK-17822, a deferred read.** In [JavaGcCleanerWrapper.java](https://github.com/apache/flink/blob/50253c6b89e3c92cac23edda6556770a63643c90/flink-core/src/main/java/org/apache/flink/util/JavaGcCleanerWrapper.java#L51), method 13407 starts a 13-edge simple receiver route at the [construction on line 332](https://github.com/apache/flink/blob/50253c6b89e3c92cac23edda6556770a63643c90/flink-core/src/main/java/org/apache/flink/util/JavaGcCleanerWrapper.java#L325-L333). It crosses method returns, the local foundCleanerManager and the initializer of the static final field CLEANER_MANAGER. At line 51 write 261641 binds to declaration 261638. [Line 158](https://github.com/apache/flink/blob/50253c6b89e3c92cac23edda6556770a63643c90/flink-core/src/main/java/org/apache/flink/util/JavaGcCleanerWrapper.java#L157-L159) reads the same declaration at node 261773 and uses it as the receiver of frame call 261774. Its ordinary shortest witness is six edges. The longer route has no audit warning. It has no closed argument/return pairs either. Which provider was selected and whether the receiver was used at runtime remain unknown.

**FLINK-25941, a shared helper.** In contrast, the 16-edge ordinary receiver witness for method 83333 takes the argument from CommitterOperator.java line 86 at checkNotNull site 1661208 and its result at site 385390 in ConfigOption.java line 107. It then crosses instance field clazz, a constructor and withDescription. At [CoreOptions.java line 385](https://github.com/apache/flink/blob/ec468160b184c5a5cc047721d6373ddc10810a71/flink-core/src/main/java/org/apache/flink/configuration/CoreOptions.java#L385-L386) write 387779 stores into DEFAULT_PARALLELISM, declaration 1719. Read 210232 in KafkaSinkITCase.java line 314 is the operand of the final call. The same declaration is used for both accesses. The earlier helper links two distinct invocations. A correct field match does not validate the rest of the chain.
