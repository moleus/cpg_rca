# Recovering missed dependencies

This exploratory protocol follows three negative results from [the intervention suite](whole/results/probes.csv). The [separate visitor](runtime/Overlay.java) extends reachability in a separate build directory. The regular visitor, stored rankings and test data are unchanged.

| Mechanism | Edge under test | Remaining risk |
|---|---|---|
| Array writes | From the assigned expression to reads of the same array declaration, unless both indexes are known distinct integer literals | Aliases, loops, overwrites, order, compound writes and object identity |
| Exception control | From an explicit throw in a directly called method to the first compatible handler parameter and calls in its block | Nested catches, implicit exceptions, rethrow, deferred execution and intervening handlers |
| Virtual calls | From overriding results to base results, and from base parameters to overriding parameters, using compiler-checked overrides | The actual receiver may be a different implementation. Missing types can prevent a match. |

The primary graph digest excludes the extra edges. Each additional relation is measured alone and in combination with the same unlimited receiver traversal. Every previously positive distance must be retained or shortened. Record all positive distances by method ID. For negative controls keep other slots, other arrays, overwritten cells, an earlier read, another implementation, an overload and an incompatible handler. Changing one input in an authored fixture checks that example only. A conservative static analysis may deliberately include a path that did not affect the two observed executions.

Recompute the original 20 fixture observations and graph digests before crediting any recovery. Run all 28 earlier full-tree builds to compare every original unrestricted distance with the archived sparse table. Check input manifests, graph digests, node and edge counts, the original rank, reachable candidates and targets. Compare method ranks both on the original pool and on all declarations plus unmatched prior methods. Apply the same 0.32/(3+d) increment with worst ties. This experiment is developmental. It never replaces a frozen test.

## Executed pairs

The cloud [JVM results](whole/results/overlay-probes.csv) reproduce the first ten fields of all 20 original tests exactly. Across all 28 pairs, changing the input changed the observed output in 12. Count a path only at positive distance.

| Traversal | Path when output changed, of 12 | Path when output stayed equal, of 16 |
|---|---:|---:|
| Original | 8 | 8 |
| Array cells | 10 | 10 |
| Direct exception handlers | 9 | 8 |
| Compiler-confirmed overrides | 9 | 9 |
| All three | 12 | 11 |

Each of the three original misses is recovered, as is a new array test with a nonliteral index. The union still excludes the other array, distinct literal index, wrong handler and overload. It includes a read before the write, an intervening overwrite and a different implementation. The equal-output count describes two executions per fixture. It does not show that no other possible input could matter. These are authored diagnostic pairs and do not estimate project recall.

## Results on the full trees

The [paired replay](whole/DETAIL.md) checks all 280 original and expanded ranks. Across the 28 snapshots of seven projects, the three additions together reach 106,776 declarations, including 44 labeled methods in 17 reports. The unlimited reference reaches 72,969 declarations, including 31 labels in 14 reports. Only the overrides restore paths in additional reports. In SQOOP-481 and TAP5-2249 the new positions of 40 and 433 are still misses. SQOOP-3082 was already a hit. Every variant retains exactly the same eight hits in both pools.

Join the [per-report outcomes](whole/results/overlay-ranks.csv) to the [expanded prior](results/project-new.csv) by issue and require identical pool sizes. Give one credit per report for either an initialized hit or any reached target. This optimistic limit for path-only promotion rises from 18 to 20 with all methods, and from 17 to 19 if the promotion requires a previously retrieved target. Even the larger limit falls short of 23. It says nothing about a method that can use other evidence to promote an unreached cause.

## Cloud replay

From the atlas directory use JDK 21, the full [whole-source cache](whole/README.md) with absolute RUN and ATLAS, and a fresh RUN/overlay. Only the authored fixtures are executed. Apache project code is parsed without annotation processors.

```sh
python3 -Bm atlas.overlay probes &&
python3 -Bm atlas.overlay graphs &&
python3 -Bm atlas.overlay score
```

[The runner](atlas/overlay.py) writes probes.csv, distances.tsv.gz and ranks.csv under RUN/overlay. The graphs step accepts the existing whole/run.py project and issue selectors for resumption. Scoring requires all 28 builds. Use a fresh directory after changing the compiler. To retain every extra edge for one report, add --dump to a separate graphs run and inspect the L records.
