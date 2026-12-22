# Which data links can substitute for each other?

A Java static field is the closest category here to a global variable. An instance field can also carry a value between calls on the same object. A local variable can take part in an inter-method path through an argument, a returned value or an object reference. The graph records possible transfers. It cannot establish the object identity or value seen by a particular failing request.

## Inventory across 1,964 snapshots

[Paired checks](results/variables74.csv) match the two observation views on parent, tree, graph digest, manifest, method counts, variable declarations, bound and unbound accesses and use, load and store counts. Each snapshot contributes once, including test sources. Versions of the same file can appear in many snapshots.

| Declaration | Snapshots with declarations | Declarations | Bound reads in 1,078 detailed snapshots | Bound writes in those snapshots |
|---|---:|---:|---:|---:|
| Local | 1,964 | 26,637,493 | 42,743,979 | 4,519,342 |
| Parameter | 1,964 | 23,079,834 | 21,761,832 | 165,558 |
| Instance field | 1,964 | 5,933,675 | 18,757,243 | 6,071,167 |
| Static field | 1,958 | 4,046,743 | 10,692,191 | 2,453,659 |

The 886 older snapshots lack per-kind access counts. For each of the 1,078 detailed ones, field reads and writes match the load and store totals respectively. Across all 1,964 snapshots there are 112,617,622 use edges, 47,104,411 loads and 13,408,911 stores. A use can have multiple reaching definitions. The inventory includes **5,367,864 unbound accesses**. Declaration coverage alone cannot show complete data flow.

## What breaks when links are removed?

[The path comparison](results/variables74-paths.csv) rechecks the [cloud ablations](whole/FLOW43.md) against graph hashes, direct edit IDs, roles, registered ranks and unlimited receiver distances for intakes 19 through 21. Group A removes the use edges for bound locals and parameters. Group B removes loads and stores for both field kinds. Every individual removal and combined removal is checked for nondecreasing distance or loss of the path. The source files and ranking stay fixed.

| Effect on reachability | Edited methods | Reports |
|---|---:|---:|
| No path in the full graph | 519 | 141 |
| A path survives removal of both groups | 181 | 124 |
| Removing A alone loses the path, removing B alone preserves it | 51 | 10 |
| Removing B alone loses the path, removing A alone preserves it | 18 | 4 |
| Either removal loses the path | 28 | 7 |
| Only joint removal loses the path | 4 | 1 |
| Total | 801 | 287 |

For a report, losing a path means losing the last path to any direct edit. Different edits can satisfy different channels. The two columns therefore describe independent partitions. Individually removing local, parameter, instance and static links loses paths to 24, 76, 43 and 3 edited methods respectively. These counts overlap.

In [LUCENE-7538](whole/results/cuts43/nineteenth/edits.csv) method 15602 has distance 3. Removing group A preserves distance 3. Removing group B leaves distance 8. Removing both leaves no path. Two other edited methods in that report still have a path of length 1, so it remains reachable as a report. On the ten difficult reports in these three intakes, seven have no receiver path to an edit. All three reachable reports lose their last path when instance fields are disabled. Removing static fields alone preserves all three. This diagnostic uses the earlier cohort definitions, including the ten-report selection in [the original audit](whole/FLOW43.md). The ranking score is unchanged throughout.

Run `prove atlas/variables74.t` for the [checks](atlas/variables74.pl) and a byte comparison of both outputs.
