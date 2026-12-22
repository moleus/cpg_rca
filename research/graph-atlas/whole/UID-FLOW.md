# UID definition and use in TRAFODION-5

This is a post-fix diagnostic of the [four witnesses](../results/uid-paths.csv). It leaves the original graph and ranking untouched. No Apache application is built or started. Use the retained mirrors and syntax packages from [the native replay](NATIVE.md). Set P to the scratch root containing the original blobs, including the two pinned changes cached by whole.native_uid, and M to the mirror directory. Use an empty output directory.

```sh
export TMPDIR=/dev/shm
out=$(mktemp -d /dev/shm/uid.XXXXXXXX)
python3 -Bm whole.uid_graph "$M" "$P" "$out"
python3 -Bm whole.uid_flow "$P" "$out"
python3 -Bm whole.uid_bridge "$M" "$P" "$out"
for file in "$out"/*.csv; do cmp "$file" "whole/results/uid-flow/$(basename "$file")"; done
python3 -Bm unittest whole.test_uid_flow
```

[Graphs](results/uid-flow/graphs.csv) covers all 3,807 native paths per revision. The original graph digest must match intake 19. The checker verifies the exact two-file diff, Git object identities, both archived witness tables and all graph endpoints. It retains path IDs because the path sets are identical. The fix has a separate anchor combining its revision and ordered native manifest. No Java CPG was constructed for the fix.

## Declarations and missing edges

[Bindings](results/uid-flow/bindings.csv) contains actual original and fixed graph edges for selected names inside each function. E numbers count all emitted E records starting at one. Use the version and function columns when looking up local node IDs. The four declarations of highOrderBits are present as static locals. There are four initializer edges, ten assignments and eighteen reads, all bound to the corresponding declaration. The normal function has a missing token in the raw declaration. The fast function has an error node. Blanking the storage macro while preserving byte offsets clears all four declaration diagnostics. In the normal function the neighboring lastTime declaration is misread as a use and four accesses per version have no binding. These gaps are retained.

The native edge vocabulary contains no operand-to-expression, assignment-value, reaching-definition or return-value edges. [Flow](results/uid-flow/flow.csv) assigns separate D IDs to that overlay. For example, in the parent normal function E4547438 initializes 6902.14. D23 carries the shift expression to 6902.69. D60 lets that assignment reach 6902.106 at line 153 in the success case. D45 connects 6902.116 to the return at line 162. D IDs are local to the function and version. The native_edge column states whether the relation already exists in the baseline.

The slice follows the high-bit contribution, including both conditional stores and the final copy. Time computations enter as operands. Their internal loops do not define any tracked value. The extractor checks this restriction. Each invocation can take the guard and succeed, take it and fail, or reuse prior state. The latter is a symbolic input. For each of six address arguments, the syntax proves the address is passed. The callee is ambiguous, so both a possible write and the prior definition survive until overwritten. Failure in the parent normal function overwrites monProcessId instead of lnxOsTid. The other three failure cases overwrite the thread input. Reaching edges are possibilities under this local model. They do not establish which path executed, the callee contract, thread safety or the returned runtime value.

## Macro and Java checks

[Definitions](results/uid-flow/definitions.csv) lists two Platform.h candidates for THREAD_P, both expanding to __thread, with possible include paths by suffix. Include search order and build flags are unknown. [Bridge](results/uid-flow/bridge.csv) checks all 731 regular Java blobs and 3,807 native blobs per version. The Java declaration pattern is a lexical indicator. Neither UID name occurs in Java. Three direct native calls have enclosing functions, none named as a conventional Java_ JNI export. The scan covers direct names only. Indirect native callers, registration tables and external libraries remain unresolved.
