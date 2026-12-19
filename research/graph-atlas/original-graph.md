# Complete trees for the 271 original reports

This is a development audit. Flink and ZooKeeper helped to design the algorithm and cannot supply an independent Top-10 estimate. The published [pair ledger](results/original-pairs.csv) has 231 Flink parents and 40 ZooKeeper parents. The replay starts with all 271, including the 74 with neither a matched log method nor a matched stack method.

## What counts as a missing cause

The historical file selection started from a different set of seeds. Reconstructing the six log methods and ten stack methods from the original link tables puts 82 of 972 edited declarations in that set, across 68 reports. In 36 of those reports every label is a root. The [earlier audit](results/virtual-original.csv) used the remaining 890 labels. Both counts are retained per issue. All 60 strict reports have at least one off-root target. Do not silently drop cases where a path has no observable starting point.

For the replay, the first six matched log methods and first ten stack methods come from the published links. The 271 sets of inputs and all 972 labels were also compared to the archived feature inputs. [Stack projections](results/original-lines.jsonl) contain only file stem, method name and line number for frame methods. The projections have 1,119 unique tuples within 165 reports. The exact mode uses these lines plus log calls. The receiver mode also allows any invocation or throw in a frame method. A broader root set may change path counts independently of source coverage.

## Stages and controls

1. Compare the first parent of the fix with the pin. Hash the sorted Java path and blob pairs. Count nonregular Java entries separately and stop on any unhandled entry. Read all regular Java blobs, including tests and examples, directly from Git. Verify each object hash, the complete manifest and the compiler's per-file inventory. No path, package, size, date or method cap applies.
2. Count declarations, bindings, expressions, locals, parameters, instance and static fields, resolved and unresolved accesses, calls and syntax diagnostics. Every source invocation must be accounted for as internal, external, uncertain or unvisited. Reconcile label paths, unique spans and expressions separately. Ambiguous or missing spans never count as a successful path.
3. For each changed declaration record its exact role and distances. Require a positive distance to a non-root method for off-root credit. Check each unlimited walk against its 24-edge version. Distinguish value flow, receiver flow and bidirectional call connectivity. The latter is a connectivity check only. No path is used to delete a method from the full pool.
4. For each walk report the number of reachable non-root method declarations, the best target distance and the counts strictly before and through that distance. This exposes ties. The prior column measures survival of the previous producer Top 10. A reachable target alone does not count as a Top-10 success.

## Cloud replay

Use the [lab prerequisites](ninth-project.md#replay-in-the-cloud) from this directory. Set `O` to a writable cloud directory containing bare `zookeeper.git` and `flink.git` mirrors of the two Apache repositories with the pinned commits. The published pairs and lines suffice. To regenerate them from the original Jira cache, use `perl atlas/original_pins.pl "$CACHE" "$OUT"` and compare both outputs with `results/`.

```sh
export RUN="$O/worker"
sh whole/build.sh
python -m atlas.test_original_graph "$O"
perl atlas/project_census.pl "$O" 0 original > "$O/census.csv"
python -m atlas.original_graph "$O" "$O/census.csv" zookeeper
python -m atlas.original_graph "$O" "$O/census.csv"
```

The optional argument schedules repositories or specific issue IDs, always with their entire tree. A missing subset remains explicit in partial outputs. The default uses one compiler CPU and a 5,500 MiB heap. Set `ORIGINAL_HEAP` to match the cloud worker's available memory. Each completed row in `$O/original-checkpoints` is atomically saved and keyed by inputs, manifest, sources of the runner and compiled graph classes. Only the case table and target distances need to persist for analysis. The Git mirrors stay reusable. The analysis does not execute project code or annotation processors.
