# How many closer methods have to be displaced?

[Per report](results/original-path-cases.csv) · [Per traversal and group](results/original-path-groups.csv) · [Compiler replay](whole/ORIGINAL.md) · [Patch review](original-review.md)

The 271 reports are development cases. Of 972 edited declarations, 890 were outside the matched log and stack methods. All 890 matched a unique graph declaration and 886 had expressions. Of 235 reports with an off-root edit, 74 had no matched method to start from. A path-only rule cannot help those reports with those roots. All 60 strict reports have a seed and an off-root edit.

Across the 271 trees the worker recorded 23,152,407 local, 23,517,535 parameter, 5,768,076 instance and 3,380,866 static field nodes. It counted 140,799,694 bound and 4,269,960 unbound accesses, 75,679,481 argument, 56,083,114 return, 35,870,943 load and 11,293,060 store edges. These are counts across snapshots. They measure neither the number of distinct variables in production nor the fraction of all possible object flows. A local may carry a reference returned to another method. An instance field may carry data across requests. Neither route requires a static field.

## Strict cases

The old producer ranking hit 17 of 60. Reach asks whether any edit was reachable. Overlap counts reports in both the prior and the reached set, even if they involve different edits. The union is an optimistic bound if all prior hits survive and **every** reachable miss becomes a hit. It is not a measured ranking.

| Search | Reach | Overlap | Newly reachable misses | Union | Worst to best Top 10 by distance |
|---|---:|---:|---:|---:|---:|
| Values | 41 | 12 | 29 | 46 | 0–8 |
| With receiver | 44 | 12 | 32 | 49 | 0–8 |
| With receiver and no depth cap | 48 | 13 | 35 | 52 | 0–8 |
| Exact frames and log calls | 43 | 12 | 31 | 48 | 3–7 |
| Calls both ways | 59 | 17 | 42 | 59 | 0–10 |

To reach 48 hits while preserving all 17, an unlimited receiver bonus would have to recover at least 31 of its 35 reachable misses. For 30 of those 35 misses at least ten methods are strictly closer. For 24 at least 100 are closer, for 20 at least 1,000 are closer and for three at least 10,000 are closer. In FLINK-33248 a missing argument guard is 31 edges away, behind 45,451 closer methods. No tie policy can put that edit in the first ten by distance alone.

Four prior hits have no unlimited receiver route at all (FLINK-1119, FLINK-6541, FLINK-7294, FLINK-7732). Hard deletion would lose them. Exact roots alone are more selective in FLINK-19552 and ZOOKEEPER-2213, both prior misses. FLINK-16262 was already a hit.

## Eight misses with no unlimited receiver path

The first five examples below have a bidirectional call connection. The ZooKeeper cases do too. Such a connection can pass through an unrelated common method.

| Issue | What the patch suggests checking |
|---|---|
| FLINK-10204 | Compare [copy width with the writer and reader](project-streams.md) on the same record variant. |
| FLINK-19401 | Compare checkpoint pointers between recoveries before downloading again. |
| FLINK-3032 | Classpath printing is diagnostic. The Java label may miss the build change. |
| FLINK-33323 | Compare executor completion with buffer disposal. |
| FLINK-38098 | Check JSON property binding at the heartbeat constructor. |
| ZOOKEEPER-1319 | The epoch update was commented out. There is no live assignment there for a slice to follow. |
| ZOOKEEPER-1496 | Distinguish the expiry thread marking a session as closing from later removal. |
| FLINK-4998 | No bidirectional call route either. Check slot count against configured virtual cores at deployment. |

These observations come from known patches. In particular, a rule that recognizes the exact fixed text would be circular. The next comparison needs to measure whether missing visits or a new signal actually change the order of methods.

## Reproduce

The [independent checker](atlas/original_paths.pl) reconstructs the seeds, labels and prior order from the original records and checks each identity against the two target ledgers. It verifies all 11 minimum distances, bounded versus unlimited agreement and consistency of tie intervals. The counts before and through each target come from the compiler histograms. They cannot be independently regenerated from the compact target ledgers alone.

```sh
perl atlas/original_paths.pl --cases | cmp - results/original-path-cases.csv
perl atlas/original_paths.pl | cmp - results/original-path-groups.csv
```

The seeded group requires both a seed and an off-root target. The tag groups use the first-pass hypothesis across all 271. Review groups use the 60 patch readings. In the case ledger, first_route gives priority to values, receiver, unlimited receiver, exact and finally unlimited bidirectional calls. A best distance of -1 means no path. In the group ledger, reached_prior counts overlapping labels, retained_prior counts reports with a shared label and overlap allows different labels. The missed_behind columns count only reachable prior misses and use nested thresholds.
