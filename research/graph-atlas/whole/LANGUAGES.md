# Additional syntax layers for intake 19

This diagnostic attaches file-local concrete syntax graphs to the exact file IDs in the [original file graphs](../results/nineteenth-files.csv). It leaves the [C and C++ receipts](results/native/coverage.csv) intact. The inputs include test, generated and vendored paths. The test flag is a [path heuristic](language_inventory.py). It never gates collection, parsing or scoring. Repeated blobs still have separate file attachments.

## Graph contract

Each N record gives a consecutive local ID, parent ID, half-open byte range, flags, hex-encoded grammar type, field and candidate role. Parent zero attaches the root to its file. Containment runs from parent to child. Bits 0 to 3 mark named nodes, errors, missing tokens and subtree diagnostics. The traversal includes anonymous children and all recovered syntax. It checks every parent against the active ancestor stack, every byte range against its parent and the node count against the parser's full descendant count.

Each E record associates a selected leaf with a digest of its exact spelling, local to this file and grammar. A potential read runs from name to occurrence. A definition, potential write or call runs from occurrence to name. The reader recomputes these digests and checks all endpoints. Counts of unresolved, single and ambiguous occurrences use the number of candidate declarations of that spelling in this file. The graph makes no cross-file or runtime binding claim. Roles use grammar node types and selected fields. Some languages have implicit declarations, nested patterns or alternative spellings that these rules miss. Assignment and declaration counts describe syntax sites, which may contain multiple names. A zero role count cannot establish absence of the operation.

The reader checks the path SHA-256, Git blob ID, historical file graph, expected category, all file IDs and grammar assignments. Every input is verified before syntax reuse by blob and grammar. A per-file receipt contains node, role and diagnostic counts plus a hash of the full stream. The per-snapshot layer digest joins the old file graph hash to ordered file ID, grammar, blob and stream hash tuples. Files with diagnostics remain in the denominator. The two .mm paths each have separate Objective-C and C++ views. Add their path counts only once. Neither grammar covers all Objective-C++ constructs. The .m suffix is treated as Objective-C, .sh as Bash, .pl as Perl and .sql as the installed SQL dialect.

## Replay

Start in research/graph-atlas with Python 3.13, the same mirrors M and retained scratch P from [the native replay](NATIVE.md). Keep Q on the same temporary filesystem as P. The collector hard-links verified local blobs and gets missing blobs by object ID or exact-path archive lookup. No programs from the snapshots run. Use the group native for previously unsupported suffixes, other for the additional JVM and script files. The latter is distinct from the original inventory category called other.

```sh
set -eu
Q=$(mktemp -d /dev/shm/languages.XXXXXXXX)
export TMPDIR="$Q" PYTHONPATH="$Q/packages:$PWD:$PWD/whole"
uv pip install --no-cache --only-binary :all: --python python3 --target "$Q/packages" \
  --index-url https://pypi.org/simple -r whole/language-versions.txt
python3 -Bm unittest whole.test_languages
python3 -Bm whole.language_inventory "$M" "$Q" "$P"
for group in native other; do
  python3 -Bm whole.language_graph "$M" "$Q" "$Q/baseline" "$group" --direct
  python3 -Bm whole.language_graph "$M" "$Q" "$Q/out" "$group"
  python3 -Bm whole.language_check "$Q/out" "$group" "$M"
  python3 -Bm whole.language_control "$Q/baseline" "$Q/out" "$group"
  for f in "$Q/out/$group"-*; do cmp "$f" "whole/results/languages/$(basename "$f")"; done
done
```

To stream an individual graph locally, take ISSUE, FILE and GRAMMAR from a files.csv.xz receipt. Run `python3 -Bm whole.language_check emit "$Q" "$ISSUE" "$FILE" "$GRAMMAR"` and pipe to sha256sum. The stream is revalidated on emission.

The direct control tags a name from its immediate parent only. In Go that yielded zero potential writes because the left operands occur inside expression lists. The second pass carries roles through selected wrappers and to the named member of a selector, keeping its receiver separate. It also distinguishes unnamed syntax tokens from identifiers. The control checks the identity of every input, parser diagnostic count and tree size before comparing the two sets of role counts. The difference measures extraction sensitivity. It cannot measure accuracy without independent labels.
