# Which native declarations have a candidate on the other side?

After the frozen Java prediction and evaluation, run this diagnostic on all ten parents. The [file inventory](results/twentysecond-inventory.csv) connects all 2,725 Java paths and 844 native paths by file ID. ETCH-69 contributes 217 native paths and MESOS-2161 contributes 627. Keep the eight empty native sets. No score, cutoff, eligibility change or new observation follows from this audit.

The [reader](whole/native22.py) regenerates each complete file graph and checks its SHA-256. It verifies the blob ID of every Java input before a separate syntax scan. It reuses the [native syntax scanner](whole/native_syntax.py) and [graph builder](whole/native_graph.py) for native scopes, globals, locals, fields, access and call candidates. The graph digest is rooted in the pre-score file inventory. For each declaration with the Java native modifier it saves an anonymous record in links.jsonl. In order, the fields are issue, Java file ID, start byte, exclusive end byte, hashed short name, status, short candidates and potential long candidates. Each candidate contains native file ID, syntax node ID and byte span.

One short candidate requires exactly one supported declaration with that name, one function definition and no matching long prefix. Duplicate owners, overloads, multiple definitions and long forms require review. The name scan cannot resolve overloaded signatures, local classes, registration tables, binary-only libraries or conditional compilation. The scanner records calls named RegisterNatives separately. A short-name match says nothing about whether the function is linked, or which argument reaches a later read. Keep these links separate from measured Java flows.

## Replay

From the repository atlas directory set R to the staged reader22, D to the verified pre-fix mirrors in W/twentysecond and S to private disposable scratch. Use the native parser versions in [the earlier run](whole/NATIVE.md) and tree-sitter-java 0.23.5. Run on the cloud host. The Java pass needs all regular Java blobs locally. The fetch step populates private compressed native blobs. Use a new S on repeat to verify the parse independently.

```sh
export GIT_NO_LAZY_FETCH=1 GIT_NO_REPLACE_OBJECTS=1
export PYTHONPATH="$PWD:$PWD/whole"
O=whole/results/twentysecond/native
python3 -Bm unittest whole.test_native22
python3 -Bm whole.native22 fetch "$D" "$R" "$S" "$O"
python3 -Bm whole.native22 build "$D" "$R" "$S" "$O"
python3 -Bm whole.native22 verify "$D" "$R" "$S" "$O"
```
