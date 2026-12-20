# Which variables made it from Java syntax into the graph?

The [thirteenth protocol](../thirteenth-inputs.md) instruments both full builds. It leaves scoring and graph edges unchanged. All new code runs in the cloud. The older [variable audit](../variables.md) used a smaller selection of files. The [full-tree counts](../original-paths.md) alone have no independent denominator for variable declarations.

## Two reconciliations

The [observer](VariableCoverage.java) enumerates distinct VariableTree objects as soon as the compiler parses each source file, before attribution can generate or remove trees. The parent determines the syntactic group. A class member is a field. Method, lambda and catch variables are parameters. Remaining declarations include locals, loop variables, pattern bindings and resources. This measures parsed trees. A syntax error can hide a declaration even from this inventory.

For each group, require the syntax count to equal the sum of four disjoint outcomes. A mapped tree has exactly one variable element in the index and its own graph node. Missing means the index contains the element but the graph has no corresponding node. Unbound means the index lacks a variable element for that exact tree, including cases rewritten or dropped by javac. Ambiguous means multiple elements map to one syntax tree. The observer never merges declarations by spelling.

Count static and instance fields separately using the compiler's classification of bound elements. Class variables are the nearest Java analogue of globals, with scope still tied to a class and its loader. Account for extra declaration nodes outside the one-to-one syntax matches, including possible generated nodes. Split bound reads and writes by declaration kind, keep unbound accesses separate and reconcile all totals against the graph. References to unknown identifiers can disappear before an access node is emitted. This check provides no denominator for all possible source references.

## Which chain can explain the observation?

The [runner](../atlas/variable_census.py) checks five small Java programs in both value and receiver modes. A value returned by a separate source method must reach the logger through a local or a formal parameter. Two additional programs pass the return value as an argument, copy it to a local, store it in an instance or static field and read the field in another method. An identically named local shadowing the field must fail to reach the observed read.

For each report record both root sets and both traversals. For each edit give the number of matching declarations and a shortest witness from an expression in that method to the observation. Each point carries its node ID, source path, line, operation and name. Edges occur in source-to-observation order. Count explicit declaration nodes on that witness, including distinct static and instance nodes. A local assignment can also reach a later read via a use edge that skips its declaration node. A missing declaration on one shortest path does not disprove an alternative route. An unmatched edit and a unique edit without a route both have distance −1 and are distinguished by the match count. Path lengths and reach must reconcile with the full audit. The original bounded traversals have a 24-edge horizon. Unbounded reach is reported separately by the paired graph audit.

These are possible flows. Aliasing, overwritten fields, the actual incoming value, execution order, feasibility and thread identity are unresolved. Even a route through an instance field may conflate distinct objects.

## Can a local survive a loop?

The [supplementary walk](LoopLinks.java) measures two possible transfers of an existing local or parameter. If the body is skipped, a read after the loop may take the definition from before the body. If the body repeats, a read at its start may take the previous iteration's last assignment. The check requires a common declaration node and method. It covers while loops, enhanced for loops and conditional for loops without a separate update expression. It excludes do-while from the skip rule. It does not solve general control flow through nested loops, early exits, side effects in the condition or a fixed point across several skip edges.

The observer reads the original edge lists without changing them. Its control must reproduce the receiver distance of every declaration. Extra edges exist only during a separate bounded traversal. The paired replay and frozen ranking never read these distances. Report new paths and shorter paths separately. Neither proves a bug.

The [controlled program](LoopControl.java) changes just the submitted integer from 9 to 11 for each case and trip parameter. This program belongs to the lab. No repository under evaluation is executed. There are eight methods and three parameters per method, with 48 executions across the two input values. The control includes overwriting a value after a loop, separate locals and a mandatory first iteration. The blocked example has a syntactic skip path, but the tested nonnegative parameters force at least one iteration. Keep this false possibility in the record. The build stage writes loop-controls.csv. The audit writes loops.csv containing both distances for each edit and each root set.
