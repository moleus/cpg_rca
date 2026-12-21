# Which variables connect edited methods to observations?

[Historical full roots](FULL-ROOTS.md) · [Cloud runner](../atlas/original_witness.py) · [Compiler observer](OriginalWitness.java) · [Controls](results/original-witness/controls.csv)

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

This run started from the [pilot code](https://github.com/moleus/cpg_rca/commit/5a2cbd891abd8c24e5ec823920b324a7edcaa188). A concurrent update extended the entry-point guard of variable_census.py to support another dataset. The guard does not run on import. Because the fingerprint covers its entire file, the active run retained the original atlas package. For those existing checkpoints, extract that package with `git archive 5a2cbd8 -- atlas | tar -x -C "$F/frozen"` into an empty directory and prefix the runner with `PYTHONPATH="$F/frozen:$PWD:$PYTHONPATH" python -PBm` in place of `python -Bm`. The seven pilot tables reproduced byte for byte after synchronization. A new build in fresh scratch uses its own fingerprint.

For a lightweight check after downloading the tables, run `python -B atlas/verify_original_witness.py` from research/graph-atlas. The [offline reader](../atlas/verify_original_witness.py) checks historical labels and distances, declaration counts, identity within each version, witness lengths, field transfers and summary denominators. In separate copies of the pilot it rejected a changed write declaration, an omitted final step and an incorrect start owner. It cannot verify the absence of an unreported path without recomputing the graph.
