# Can following more variable paths close the gap?

This diagnostic reuses the [17th](seventeenth-review.md), [18th](eighteenth-review.md), [19th](nineteenth-review.md) and [20th](twentieth-results.md) evaluations. Each panel keeps its own primary ranking. The common comparison uses the registered order. We chose the joint analysis after seeing the results, so the four panels do not constitute a fresh test of one policy.

## Selection and coverage

Keep the clean strict remote reports with no recognized edited frame, restricted to separate families after the later screens. Remove the [enclosing-only](enclosing-sensitivity.md) label in WAVE-333. It changes the primary rank from 10 to 14 and leaves the nearest call distance at two. Among the 25 remaining reports across 14 repositories, use the same difficult group as intake 20. The shortest positive mixed call distance to any direct edit is at least three, or none is reachable. These are graph distances from observations. They do not reconstruct an execution.

| Panel | Order | Difficult reports | Java paths parsed | All methods retained | Edits mapped | Earlier retrieval | Retrieval with receiver constraint | Top ten |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 17 | union | 5 | 5,280 | 42,288 | 10 | 8 | 4 | 1 |
| 18 | isolated | 3 | 5,358 | 38,767 | 7 | 4 | 0 | 2 |
| 19 | mass agreement | 2 | 2,972 | 54,844 | 2 | 1 | 0 | 0 |
| 20 | distant | 3 | 1,752 | 10,640 | 11 | 11 | 2 | 1 |
| Total | | 13 | 15,362 | 146,539 | 30 | 24 | 6 | 4 |

The 13 reports span nine repositories. Counts include files and candidates once per snapshot. All 30 edits have file, declaration, expression and candidate coverage. Earlier retrieval covers 11 reports. Its intersection with receiver reach covers four. Both orders hit the same four reports. Eleven hits are required. The two disconnected cases are both misses.

## A deliberately optimistic rescue test

Suppose an oracle could identify the right method whenever it has a receiver path, preserving every existing hit. Within 24 edges there are seven such edits in five reports. Two of these reports are already hits on the very same edit, even with frame roots alone. Removing the depth limit adds only FOP-3129 at distance 53, already ranked sixth. This hypothetical improvement takes either order to **7/13**. Six misses would still need different evidence or a change to how methods without a path are ranked. The calculation bounds this specific rescue rule only. A path can include uncertain calls or different objects. It cannot prove a particular value reached a failure.

Even this gives credit for incidental edits. In [EAGLE-491](seventeenth-review.md) the path ends at a spelling correction ranked fifth. The constructor overwriting the list is 18th at initialization and 16th for both orders in this table. It has no receiver path in this projection. An exact-line projection reaches it. In SLIDER-1236 the only Java edit changes a log while the startup behavior changes in Python. Retaining those reports in the denominator and requiring behavior edits where reviewed in panels 17 and 18 leaves **3/13** hits and at most **5/13** under the same rescue rule. Both later panels still get credit for any direct edit.

The [isolated state trials](whole/STORAGE_TRIAL.md) show one way to test an assumption about a path. In GUACAMOLE-942, deleting the last element after creating a live view can leave an empty collection at the next operation. The fixed fragment skips that operation for this schedule. No receiver path to the edit was available in this panel. The synthetic example supplies no evidence about which schedule ran in production.

[Per report](results/panel-routes.csv) · [Per direct edit](results/panel-route-edits.csv) · [Join and checks](atlas/panel_routes.pl). Run `prove atlas/panel_routes.t` from the atlas directory. A negative distance denotes absence in that projection. The frame-only channel has a 24-edge limit. The receiver channel records the full distance.
