# Intake 19 native syntax graph

This diagnostic attaches native declarations and potential accesses to the [frozen file graph](../results/nineteenth-files.csv). It leaves all original Java graphs, ranks and intake rules unchanged. The source inventory comes from [FileKind](../atlas/FileKind.pm). Counts refer to file occurrences within each parent. A shared blob still produces separate nodes for every path. There is no cap on file count, methods or candidate matches.

## Replay

Run from research/graph-atlas with Python 3.13, Perl, Git, curl and the retained intake 19 bare mirrors in I. Use fresh scratch in memory. The nested mirrors below contain metadata for the eight Arrow submodule pins. Each single-issue replay uses only its own inputs.

```sh
set -eu
Q=$(mktemp -d /dev/shm/native.XXXXXXXX)
M="$Q/mirrors"
mkdir "$M"
for repo in "$I"/*.git; do ln -s "$repo" "$M/"; done
perl atlas/pin_trees.pl "$M/nested" results/nineteenth-nested.json
uv pip install --no-cache --only-binary :all: --python python3 --target "$Q/packages" \
  --index-url https://pypi.org/simple tree-sitter==0.27.0 tree-sitter-c==0.24.2 tree-sitter-cpp==0.23.4
export PYTHONPATH="$Q/packages:$PWD:$PWD/whole"
python3 -Bm unittest whole.test_native
python3 -Bm whole.native_sources "$M" "$Q" TRAFODION-5
python3 -Bm whole.native_graph "$M" "$Q" TRAFODION-5 > "$Q/first.csv"
sed -n '1,2p' whole/results/native/coverage.csv | cmp - "$Q/first.csv"
python3 -Bm whole.native_uid "$M" "$Q" | cmp - whole/results/native/uid.csv
python3 -Bm whole.native_graph "$M" "$Q" TRAFODION-5 --emit | sha256sum
```

For broader replays substitute `trafodion` or `all` in the sources and graph commands. Use the same selection in both. The first row remains TRAFODION-5. The graph generator writes CSV to stdout and progress to stderr. With `--emit`, select exactly one issue and pipe the full ASCII graph to a consumer. The local stream includes identifier names and should remain private. Compare its hash with graph_sha256. Syntax caches are temporary. Rebuild them in fresh scratch when checking parser reproducibility.

The inventory reader hashes the original file graph stream, including nested trees and link accounting. It uses node IDs and exact path bytes from that verified stream. Acquisition reads GitHub archives as streams without unpacking paths on disk, or fetches missing Git blobs into a temporary bare repository. An optional pre-downloaded archive in scratch must be named PARENT.tar.gz. Every accepted file must reproduce its Git object ID. Storage deduplicates by that ID. A path omitted by an archive can still be filled by its exact object. Failed transfers leave explicit absent counts. The coverage digest is SHA-256 over compact JSON arrays of path hex, file node ID, blob ID and status in raw path order, with LF after each. C files use the C grammar. Uppercase .C, C++ and headers including .h use the C++ grammar. Other native suffixes are inventoried and verified without claiming parser support. Files outside FileKind's native set stay in the original file graph.

## Graph and limits

The initial JSON line identifies the file graph. F rows give its file ID, blob, grammar and digest over ordered local syntax records. F followed by the decimal file ID is the file node. N rows give an ID formed from file and local ordinal, kind, half-open byte offsets, inclusive one-based lines, JSON name, explicit static flag and qualified-access flag. S rows are name groups or unresolved placeholders. E rows give a directed role, source, destination and optional resolution state. Contains goes from parent to child. Writes go from occurrence to destination and reads from source to occurrence. Updates have both edges. Initializers write to their declaration. Calls go from a call site to a function, prototype or name group. Candidate edges enumerate alternatives. The file layer connects the streams to existing source nodes. This does not resolve Java to native dispatch.

Unqualified accesses use the nearest recorded local or parameter scope encountered so far. The fallback considers the exact spelling across all global variables and fields, or functions and prototypes for calls. A single syntactic candidate is recorded as unique. Several candidates remain ambiguous, even for an overload, redeclaration or duplicate tree. Unknown names get no invented destination. Indirect calls and writes with no simple naming chain are counted separately. The receiver of a member assignment can still yield a read. No receiver type, macro expansion, header resolution, complete scope rules, alias analysis or build configuration is assumed. The counts describe syntactic possibilities and may include non-executed code, declarations in conditional branches and incidental identifiers.

ERROR, missing tokens and residual diagnostic nodes with no visible erroneous child are separate counters. When the parser returns an ERROR root, the file remains counted under error_roots. Partial declarations can survive a diagnostic. Unknown declarators are retained. The source and graph counts are not evidence of runtime execution or full semantic coverage.

[UID check](native_uid.py) obtains the four pinned versions in an isolated object store and reproduces all 36 rows from [uid_layout.pl](../atlas/uid_layout.pl). It then maps zero-context old-side hunks to the original Java ID or native unit and functions. The two C++ changes at old lines 118 and 214 belong to distinct functions. The earlier file-level hunk stays at the unit. This use of fix information occurs only in a separate validation after the pre-fix graph is defined.

## Integrity checks

The [independent reader](native_check.py) checks coverage, diagnostics, resolution totals and the graph stream. For each file it requires contiguous local IDs, checks both endpoints of every emitted edge against the file, local node and symbol inventories, compares edge counts and verifies the graph digest. It also checks the kind and span of each labeled C++ node. Run the first command on the complete 70-row receipt. The second works with the initial single-row result as well.

```sh
python3 -Bm whole.native_check
python3 -Bm whole.native_graph "$M" "$Q" TRAFODION-5 --emit | python3 -Bm whole.native_check TRAFODION-5
```
