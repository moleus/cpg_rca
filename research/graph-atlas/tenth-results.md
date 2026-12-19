# Tenth primary test — 11 hits in 41 reports

The [predeclared score](tenth-project.md) loses one Top-10 hit and gains none against initialization. Its observed recall is approximately **26.8%**, below the 33 hits required for 80%. The [per-report audit](whole/results/tenth/prior-audit.csv) identifies FALCON-829 moving from rank 10 to 11. The previous 32-case test suggested a one-hit benefit for distance, which did not repeat on these projects. No claim of a reliable negative effect follows from one discordant pair. See the [paired controls](whole/results/tenth/prospective-comparisons.csv).

## Coverage before ranking

| Stage on the 41 cases | Direct count |
|---|---:|
| Tracked Java paths processed across snapshots | 45,727 |
| Method declarations, including test code | 443,014 |
| Prior pool | 50,831 |
| Labels in prior pool | 202 of 244 in 33 reports |
| Labels in source files, in declarations and in expanded pool | 244 of 244 in 41 reports at each step |
| Labeled declarations containing a modeled expression | 243 of 244 |
| Variable declarations, local / parameter / instance / static | 478,154 / 453,397 / 104,216 / 85,474 |
| Bound / unbound variable accesses | 3,207,531 / 103,833 |
| Source calls / other resolved / uncertain / unvisited | 1,425,661 / 603,740 / 841,529 / 551 |
| Values without receiver links | 21 labels in 15 reports |
| With receivers through 24 edges | 29 labels in 17 reports |
| With receivers and no depth bound | 56 labels in 27 reports |
| Any reached expression on a replaced or deleted line through 24 edges | 15 labels in 11 reports |
| Old pool after hard receiver filtering | 26 labels in 16 reports |
| Hard filter Top-10 | 6 of 41 |

[Both root policies](results/tenth-gate.csv) retain all files and method candidates before filtering. The restricted view keeps the earlier root budget for a paired comparison. The other view supplies all extracted roots. Primary hit counts and the number of cases reached agree in both. The missing expression is in BROOKLYN-383. The [edit audit](whole/results/tenth/edit-summary.csv) also includes 17 insertion-only labels with no old edited line. Method membership, existence of a static path, overlap with an edit and observed runtime dependence are different tests.

The [optimistic limit](atlas/ninth_gate.pl) for a strategy allowed only to promote reachable methods and preserve all current hits is 23 reports at depth 24 and 32 with no depth bound. This uses exactly the present origins, edges and initial ranking. A different relation or independent score can exceed it. Do not filter away an unconnected method. The method missing from the old pool can be present in the new graph and still have no discriminating observation.

## Where the score failed

| [Evaluation group](results/tenth-reviews.csv) | Reports | Initial | Distance | Hard filter |
|---|---:|---:|---:|---:|
| Primary | 41 | 12 | 11 | 6 |
| Excluding Falcon | 22 | 9 | 9 | 4 |
| No changed filename stem in logs and outside frame files | 34 | 9 | 8 | 4 |
| One labeled method | 16 | 2 | 2 | 2 |
| Clearer commit link | 38 | 12 | 11 | 6 |
| Five or fewer labels | 33 | 7 | 6 | 4 |

Across the entire intake, 731 labels map to 171 reports. Nine without identifiable old methods stay in the 180. Both initial and distance scores give 42 hits. [Pre-report history](whole/results/tenth/history-summary.csv) gives 12 in the primary group, with one gain and one loss. Recent activity alone matches the broader history model's count. The [review](tenth-review.md) explains why a listener can hold the wrong value even with two correctly declared fields, and how copying a collection preserves a bad element.

## Independent checks

The [cloud replay](whole/TENTH.md) verifies all 2,520 ranking rows, including the controls, and the [source inventory](whole/INVENTORY.md) spans 736 snapshots. The same source list and compiler graph digest repeat between views. Across snapshots, different source versions can yield the same graph digest when a literal, synchronized modifier or SQL string changes. Keep source manifests and revisions with every graph.

```sh
perl atlas/ninth_gate.pl --tenth whole/results/tenth prior all | cmp - results/tenth-gate.csv
cmp results/tenth-gate.csv whole/results/tenth/tenth-gate.csv
perl atlas/ninth_gate.pl --reviews --tenth whole/results/tenth prior all | cmp - results/tenth-reviews.csv
```
