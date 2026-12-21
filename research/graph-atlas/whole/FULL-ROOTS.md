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
