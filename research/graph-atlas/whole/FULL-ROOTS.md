# How much evidence did the original root lists leave out?

[Historical protocol](../original-graph.md) · [Trace reconciliation](../stack-repairs.md) · [Root extraction](../atlas/full_roots.py) · [Full graph replay](../atlas/full_replay.py)

## Paired development experiment

Keep the full [271 coverage builds](COVERAGE.md) as the reference. The earlier projections had a seed budget of six log methods and ten stack methods, with at most ten log matches saved in each link record. Ten reports already have ten saved log matches and 82 have ten saved stack matches. Reading more rows from these records cannot show what the extractor discarded.

Read each pinned Java manifest in full. Recompute log templates with the same parser as the historical project, caching the method labels and log records by source digest. Verify the archived production log prefix exactly. Keep every matching template across all sources for the new run. Include every method matching a [decoded frame](../results/stack-original.tsv) by file stem and method, including overloads. Preserve earlier stack methods and exact source positions by union. No issue-specific limit is applied. These are possible locations. Matching a method does not prove execution, especially for overloaded methods, duplicate classes and nonproduction sources.

Run the same graph compiler and traversals, retaining all Java files and methods. Check every original graph digest and inventory, ensure all previously observed roots survive and record the changed number of candidate methods with no root role. Check each of 972 edited declarations against the reference. Report edits newly treated as roots separately. For any edit still outside the roots, reject a lost or lengthened route under the same traversal. Count opportunities for reach, ranking gains and losses and changes of direct visibility separately. The original strict group and the [55 reports without a direct trace contact](../results/frame-sensitivity.csv) are fixed before the new run.

## Reproduction in the cloud

Use the original pinned Flink and ZooKeeper mirrors under O, the [archived parser and environment](../ninth-project.md#replay-in-the-cloud), and all available original Jira pages covering the 271 reports. The [fetcher](../atlas/data.py) can retrieve missing pages. The replay verifies each description against its recorded SHA-256. The test uses identical content at 14 paths, including a test source, to check that caching retains every match.

```sh
export RUN="$O/worker" PYTHONHASHSEED=0
python -Bm atlas.test_full_roots "$O" flink
python -Bm atlas.full_roots "$O" zookeeper
python -Bm atlas.full_roots "$O" flink
python -Bm atlas.full_replay "$O" FLINK-16262 FLINK-29816 FLINK-9842 ZOOKEEPER-1319
python -Bm atlas.full_replay "$O"
```

Preserve the two root count tables under O/full-roots, and cases.csv and targets.csv under O/full-replay. The first replay writes pilot tables. The last uses the same content-checked checkpoints and requires all 271 inputs. The SQLite file in O/full-roots holds only derived syntax data. It can be regenerated after the two count tables and final replay have been verified.

### Frozen inputs and compiler

Use the [runner at 16242a7](https://github.com/moleus/cpg_rca/tree/16242a7108056d8caedda9914c7167e796cb894e/research/graph-atlas) in an isolated copy. For exact class bytes, take `whole/Whole.java` and `whole/worker.py` from the [coverage revision](https://github.com/moleus/cpg_rca/tree/fe1290845ba0f04d8c3078d90365deb353613efa/research/graph-atlas) before running the commands above. This excludes the later optional logInfo code. Use JDK 21.0.13, Python 3.13.5, tree-sitter 0.27.0 and tree-sitter-java 0.23.5. Leave ATLAS_INTAKE, WHOLE_SWAP, WHOLE_PLACEBO and WHOLE_CLASSES unset. The archived scripts, Apache build.py and fetch.py and Jira pages can be linked under O at their original relative paths. No project program or annotation processor runs.

All 271 distinct descriptions matched the archived hashes. The 14-path fixture passed twice against one cache entry, including the test path. The negative control rejected a lost route. The rebuilt compiler matched all 21 coverage class files byte for byte.

### What the reports contain

These are excerpts in Jira descriptions. The [line filter](https://github.com/moleus/cpg_rca/blob/61aee5224dc357846c9017a79742b81e2ff782aa/research/rca-evidence/apache/build.py) requires a recognized severity in the first 180 characters and either a clock or the accepted severity prefix. It excludes recognized stack lines. Count each yielded line, and classify ERROR by the first matched severity. For frame counts sum `fixed_frames` in [the reconciled records](../results/wrapped.csv). The 55-report subset requires strict eligibility and zero original and repaired method contacts with the edit. It still includes reports with stacks.

| Fixed reports | Log lines | Median | One line | At most two | No ERROR | Decoded frames | No frames |
|---|---:|---:|---:|---:|---:|---:|---:|
| All 271 | 1,721 | 2 | 119 | 181 | 104 | 6,406 | 76 |
| Strict 60 | 521 | 2 | 22 | 33 | 31 | 1,068 | 22 |
| No method contact 55 | 364 | 2 | 21 | 31 | 28 | 881 | 22 |

To isolate the 2,000-character limit, apply the same filter before slicing the accepted text. Only FLINK-23420 has a longer line (2,763 characters). Replacing its prefix with the complete line in the same three-line input raises matches from two to four in both source scopes. This separate check is outside the strict group. The paired run keeps the historical line filter. The fraction of application events missing before collection cannot be inferred without the corresponding runtime streams.
