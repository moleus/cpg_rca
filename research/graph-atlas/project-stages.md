# Which off-stack bugs still have no useful route?

The [case ledger](results/project-stages.csv) and [group table](results/stage-groups.csv) cover the 118 primary reports from 23 projects in three recent waves. Each report passed the [frozen difficulty check](ninth-project.md) with no target in the prior visible stack. The stricter sensitivity group excludes targets in the expanded frame files too. Each report stays in its original cohort. These pooled comparisons are retrospective. A hit means that at least one changed method made the first ten at its worst tied position. An edited method is a proxy for the cause.

## From files to labels

| Check | Observations across pinned revisions |
|---|---:|
| Java files parsed | 157,286 |
| Explicit declarations / declarations with bindings | 1,484,783 / 1,439,835 |
| Graph nodes / edges | 30,226,363 / 40,605,098 |
| Local declarations / parameters | 1,450,645 / 1,422,328 |
| Instance / static field declarations | 337,784 / 264,398 |
| Bound / unbound accesses | 9,647,187 / 308,968 |
| Source calls / other resolved / uncertain / unvisited | 3,575,207 / 2,093,757 / 2,250,239 / 58,220 |
| Labels in the old candidates | 435 / 627 |
| Labels with file / unique declaration / expression | 627 / 627 / 621 |
| Labels in the expanded candidate union | 627 / 627 |
| Labels retained by intersecting the old pool with receiver paths | 81 / 627 |

The union has 1,484,816 method occurrences including unmatched legacy entries. The old candidates missed **every** target on 15 reports. Restoring those methods recovered all 45 missing labels in those reports but none of the 15 entered the first ten with the initialized, distance or combined score. The source inventory solves one of the problems. The analysis still has missing bindings, unresolved calls and no runtime object or request identity. A path through an instance field may connect two different objects. A static field need not be the only state shared across callbacks.

## All available observations

| Cohort | Cases | Value path | With receiver | Unlimited | Calls either way | Survive hard filter | Initialized Top 10 | Distance Top 10 | Hard Top 10 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Ninth | 32 | 11 | 14 | 18 | 29 | 14 | 11 | 12 | 8 |
| Tenth | 41 | 15 | 17 | 27 | 38 | 16 | 12 | 11 | 6 |
| Eleventh | 45 | 12 | 14 | 17 | 38 | 12 | 11 | 10 | 5 |
| Pooled | 118 | 38 | 45 | 62 | 105 | 42 | 34 | 33 | 19 |
| Outside expanded frame files | 100 | 27 | 33 | 50 | 88 | 30 | 28 | 28 | 15 |

Path columns count reports with at least one edited method reachable, independent of rank. The normal budget is 24 edges. The unlimited column removes that depth bound for receiver flow. Call connectivity can turn around at a shared caller or callee. It cannot certify propagation. Using distance gains LENS-342 (13 to 10) and loses FALCON-829 (10 to 11) and QPID-5791 (7 to 11). The hard filter would discard every target on 18 previous hits. Retain the full union and use paths for scoring. Do not treat log order alone as evidence that a writer could not have caused the failure.

## Where to look next

Assign each initialized miss to its first available route in this order. The [code](atlas/project_stages.pl) keeps overlapping evidence as separate columns.

* 25 already have a value path within 24 steps. Another four need receiver edges and 14 need more depth. These need discrimination among competing paths.
* Thirty have only a bidirectional call connection after checking the exact frame-line route as well. **Eleven have none of these routes**. These include the [socket map](project-maps.md), [mark and reset](eleventh-review.md), a [missing implementation and questionable labels](path-diagnosis.md). They have different failure modes.
* On the [41 misses outside the ten symptom families](project-symptoms.md), unlimited receiver paths reach 21. Adding exact roots and full identifying names from log, exception and frame tokens reaches 24. The 41 include 35 with a call connection. This makes exceptional and callback control transfer worth separating from ordinary call proximity.

Even a perfect reranker restricted to promoting methods with an unlimited receiver path, a positive exact-frame search or an identifying name in the observable trace would reach at most 85/118 while retaining every initialized hit. Substituting words from the entire original description in the name test gives 95/118, exactly the pooled requirement, but that text can contain a diagnosis. These are optimistic gates on existing evidence. They measure neither actual scores nor a limit on new graph representations. Neither bound applies to independent future data.

## Reproduction

Run [each wave's scoring checks](whole/ELEVENTH.md) first. From the atlas root, the last two comparisons work entirely from committed tables. The [eleventh cause breakdown](results/eleventh-reviews.csv) and [name controls](results/eleventh-channels.csv) extend their earlier counterparts.

```sh
perl atlas/ninth_gate.pl --reviews --eleventh whole/results/eleventh prior all | cmp - results/eleventh-reviews.csv
perl atlas/project_channels.pl "$W" eleventh | cmp - results/eleventh-channels.csv
perl atlas/project_stages.pl | cmp - results/project-stages.csv
perl atlas/project_stages.pl --groups | cmp - results/stage-groups.csv
```
