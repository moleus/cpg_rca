# How far is a distant fix?

**The old producer ranking finds 8 of 27 reports at least three call steps away or disconnected.** For these reports the full graph has an unrestricted receiver-inclusive path to an edit in 17 cases. Keeping every existing hit and solving every other case with a path gives an optimistic ceiling of 20. The target needs 22. Among the 24 reports that also lack the edited file name in the recognized evidence, this ceiling is 18 and the target needs 20.

## Separating direct evidence from inference

These are retrospective restrictions. The original denominators and predictions remain unchanged. The [report ledger](results/remote-distance-cases.csv) covers all 271 original reports and the [breakdown](results/remote-distance.csv) separates the 60 difficult ones. A report leaves a row when **any** edited method violates its cumulative restriction. The old retrieval columns count reports with any and all edits retrieved. The producer hits use the actual saved top ten, separate from presence in the retrieval pool.

| Remaining reports | Count | Edits | Any retrieved | All retrieved | Producer hits | Unrestricted receiver path | Union | Required |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Original difficult group | 60 | 246 | 50 | 34 | 17 | 44 | 50 | 48 |
| No matching frame method after line repair | 55 | 237 | 46 | 31 | 15 | 43 | 47 | 44 |
| No edited method with a logging or stack role | 54 | 234 | 45 | 30 | 14 | 42 | 46 | 44 |
| No edited method one call away | 48 | 206 | 40 | 26 | 13 | 36 | 40 | 39 |
| Also outside every recognized frame file | 42 | 186 | 34 | 22 | 12 | 31 | 35 | 34 |
| Also outside two call steps | 27 | 92 | 19 | 13 | 8 | 17 | 20 | 22 |

The [checker](atlas/remote_distance.pl) reconstructs the closest target from 972 methods in the [expanded evidence replay](whole/FULL-ROOTS.md). A role counts as zero. Otherwise use the shortest walk through resolved source calls in either direction from any active method. No route has code −1 and stays in the evaluation. The data columns use only positive paths to non-root edits. Edges can cross callers or objects that cannot coexist in one execution. Missing call edges can inflate the apparent distance. An edited method in the same file as a logger may remain if no frame names the file. The result is a sensitivity analysis of this graph.

The union bounds a fixed ranking with only nonnegative bonuses for reachable methods, with no change to the relative order of non-reachable methods. It even lets a perfect oracle choose between routing and the original list. Other evidence, new edges and different rankings can exceed it. Sorting just by unrestricted value, receiver or mixed call distance gives **zero** Top-10 hits in the 27 under pessimistic ties.

## Where the other seven fail

The [patch readings](original-reviews.csv) identify what an additional observation could test. None of these seven has a positive receiver path or a producer hit. Six have a mixed call walk.

| Report | Call steps | Evidence to check |
|---|---:|---|
| FLINK-19401 | 4 | Compare checkpoint references on successive recovery attempts. |
| FLINK-3032 | 3 | The changed method prints the classpath. A change to diagnostics is weak evidence of a causal repair. |
| FLINK-33323 | 4 | Compare executor termination with disposal of the read buffer pool. |
| FLINK-38098 | 6 | Check property binding on the request type named by the error. |
| FLINK-4998 | None | Compare requested virtual cores with the configured limit before deployment. |
| ZOOKEEPER-1319 | 4 | The epoch assignment was commented out. No active write exists there in the parent. |
| ZOOKEEPER-1496 | 4 | Distinguish the start of expiry from the later removal of session state. |

## Direct type clues

The [evidence audit](atlas/explicit_types.pl) rechecks description fingerprints for the 271 originals and 243 difficult reports from intakes 9–16. It checks all edited file stems against recognized frames including repaired ones, severity-filtered log records and main exception headers. Stems are case-sensitive tokens. A common name can match in unrelated text, and a message may point directly to the code without naming the file. See [the missing logging role in MRELEASE-618](short-owner.md). No title, narrative or fix is used to extract a format type.

Only FLINK-38098 triggers the narrow [format diagnostic](atlas/FormatBinding.pm) in these 514 reports. A single file in the parent matches the extracted type. Its [annotated field and one-argument creator](https://github.com/apache/flink/blob/a7aabb8c8a386580f0be3e4681971e834d53523c/flink-runtime/src/main/java/org/apache/flink/runtime/rest/messages/JobClientHeartbeatRequestBody.java#L26-L35) lead to exactly the labeled span, lines 32–35. The [fix](https://github.com/apache/flink/commit/d4b2a721f06b8d1fef2c35ed3c20f5da8cffc240) adds the parameter annotation and the diagnostic disappears. This source pattern was developed on that example. It can miss alternative creator syntax, comments and settings that affect binding. There are no independent positives and no change to Top-10 scores.

Of the 27 distant reports, FLINK-38098, FLINK-7978 and ZOOKEEPER-1898 mention a matching stem. Removing them leaves seven producer hits, 15 paths and four reports with both. Among [the 243 later reports](results/explicit-types.csv), 196 lack direct stem matches. After also removing projects in the [original archives](archive-overlap.md), 132 remain. They have 36 initialized hits and 59 unrestricted receiver paths with overlap in 19 reports. Their optimistic union is 76 of 132 against 106 needed. Call adjacency has **not** been checked for this later group. These are historical observations from different projects and scoring protocols.

[Counts by intake](results/explicit-groups.csv) · [Intake 15 frame sensitivity](results/frame-fifteenth.csv) · [Intake 16 frame sensitivity](results/frame-sixteenth.csv)

## Replay

From this directory, use the [archived descriptions and pinned mirrors](stack-repairs.md). For the source check make both versions of the Flink request file available in the local mirror. The tests disable automatic Git object downloads.

```sh
for wave in fifteenth sixteenth; do
  perl atlas/wrapped_frames.pl "$W" "$wave" > "$W/wrapped-$wave.csv" &&
  cmp "$W/wrapped-$wave.csv" "results/wrapped-$wave.csv" || exit 1
done
EXPLICIT_INPUTS="$W" prove atlas/explicit_types.t atlas/checkpoints.t
```

Omit the environment variable to verify only the stored tables and synthetic controls.
