# Five-project test of cross-class producer search

The [frozen model](https://github.com/moleus/cpg_rca/commit/728b1793b825bf59f9fe8bef6af4d35931a4e85c) found a changed method among ten in **15 of 72** difficult cases (estimated recall 20.8%). A simple standalone symptom and symbol score found 17. Reaching 80% on this set would require 58 hits. The primary ranking missed that mark by 43 cases. The five projects are now development evidence.

[Protocol](handoff-protocol.md) · [Per-case audit](results/handoff-audit.csv) · [Scores by project and cause](results/handoff-summary.csv) · [Paired comparisons](results/handoff-contrasts.csv) · [Patch interpretations](next-reviews.csv)

## Loss accounting

The input comprised 374 linked reports with log-like lines among 9,104 fixed bug reports. Sixteen had no mapped method in the prior tree. Another 155 had no resolved logging site. Among the rest, 52 touched a logging method, 26 another method in the anchor file and 10 a direct neighbor. Of 115 distant patches, 43 touched a resolved stack method. The remaining 72 are the primary population. Under the stricter filter excluding any patch in any decoded frame file, mixed found 14/65.

Javac and the index agree on all 1,126 mapped spans. Of 3,146 old-side hunks, 1,512 fall outside the scanned methods. KARAF-1624 had three javac diagnostics and no mapped methods. Agreement on an empty set provides no coverage guarantee. GIRAPH-659 has only movement or trivia within its mapped methods and is outside the primary population.

| Stage | Incidents |
|---|---:|
| At least one answer retrieved before expansion | 55 |
| At least one after expansion | 62 |
| All mapped answers retained | 54 |
| No retrieved answer | 10 |
| Best answer beyond rank 100 | 23 |
| Best answer at 31–100 | 17 |
| Best answer at 11–30 | 7 |
| Best answer in ten, with a substantive token change | 15 |

All seven newly retrieved cases came from CXF. None reached ten. Every one of those seven was also outside the frame files. The 20 cases with a direct relation to a changed method yielded just three displayed matches with that relation. The link can involve a different value. OOZIE-2583 connects through the workflow user while the patch resolves default variables. RATIS-2349 joins a gRPC wait to a Netty send on the generic type CompletableFuture.

## What transferred

| Project | Eligible | Retrieved | Names | Plain | Bridge | Mixed |
|---|---:|---:|---:|---:|---:|---:|
| Ratis | 14 | 12 | 5 | 4 | 4 | 4 |
| Giraph | 1 | 1 | 0 | 0 | 0 | 0 |
| Oozie | 8 | 8 | 4 | 2 | 3 | 2 |
| Karaf | 10 | 10 | 5 | 3 | 4 | 4 |
| CXF | 39 | 31 | 3 | 3 | 5 | 5 |

With identical candidates, adding the relation features changed 12 hits to 16. The four gains were OOZIE-1622, KARAF-6170, CXF-2448 and CXF-9195. Only two have a direct relation to an answer. The exploratory two-sided exact sign test gives p = 0.125. The primary blend gained six and lost five against the previous hidden score (p = 1). The project clusters, small counts and multiple comparisons limit these checks. Including the editable issue title gave 24/72 in the combined diagnostic.

I reviewed the summaries and patch excerpts for every eligible case. Labels are single working hypotheses assigned after scoring. Several patches address multiple concerns. Conversion and schema handling scored 4/24, lifecycle 1/10, state 1/5, coordination 2/8, concurrency 0/4, failure handling 0/2, configuration 3/13, dependencies 1/2, observability 2/3 and network retries 1/1. No inference about general reliability follows from a single success.

## Two missing writes

**KARAF-3906** has a useful link from LogServiceImpl.getEvents to LruList.clear through elements. The model still ranks clear at 562. The [parent implementation](https://github.com/apache/karaf/blob/4df3c711414175ad77991f093e9fbff8fc9fdf0e/log/src/main/java/org/apache/karaf/log/core/internal/LruList.java) zeroes both cursors and replaces the array. When the cursors coincide, size uses the old full flag. The consumer iterates that many null elements and dereferences the first one in DisplayLog.execute.

The [probe](runtime/OccupancyProbe.java) compiles the entire original list with two minimal logging interfaces. It enumerates all sequences of length 0–5 over add and clear on two objects, separately for capacities 1–5. In 6,825 runs per revision, 844 parent sequences ended with null elements and zero did after the [fix](https://github.com/apache/karaf/commit/162f583d210a52d1521313411cd6d7810193221f). Every first faulty transition in a failing sequence was a clear on a full instance. The peer never gained nulls. Capacity five cannot fill and clear within the bound. [Counts and shortest paths](results/occupancy.csv) were identical across three JVM invocations. The predicate is observed before the display call. This is a reduced component test.

**TEZ-1912** provides a second mechanism. The normal writer ends a repeated-value run before emitting EOF. The in-memory override skipped that conditional step. In the [parent and fix probe](atlas/marker.py), eight original methods implement record boundaries on a one-byte subset of Hadoop variable integers. A harness supplies key grouping, counters and in-memory streams. Four sequences ending in repeated keys fail only in the parent. Inserting the missing byte fd yields the identical fixed stream. Removing it from the fixed stream reproduces the failure at the identical offset. A repeated key followed by a different key passes in both. See the [24 traces](results/marker.csv) and [upstream change](https://github.com/apache/tez/commit/f1f87c1c81c29e1a1be69dc3261a28cd7151f2b9). TEZ-1634 instead changes who finishes the compressed stream. A shared integer utility cannot discriminate those paths.

These probes were designed after diagnosis and contribute no independent hits. The stronger signal to test is disagreement between coupled fields or overrides reachable from the consumer. A plain read-to-write search cannot point to an assignment that never ran. Negative evidence from an incomplete pre-run cannot justify deleting a possible producer.
