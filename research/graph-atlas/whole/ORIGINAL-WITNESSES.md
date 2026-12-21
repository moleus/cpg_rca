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
