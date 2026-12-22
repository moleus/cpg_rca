# Which distant edits would a graph filter remove?

The four consecutive evaluations in [15](fifteenth-review.md), [16](sixteenth-review.md), [17](seventeenth-review.md) and [18](eighteenth-review.md) have 25 primary reports in 12 repositories. **The hard filter keeps a possible answer for 13 reports. The target needs 20.** The filter requires an earlier score, a unique method and a positive receiver distance within 24 edges. The unfiltered comparisons score every candidate. A distance limit used for one diagnostic does not limit construction of the project graph.

[Per-report measurements](results/remote-panel.csv) · [Reader](atlas/remote_panel.pl) · [Count checks](atlas/remote_panel.t) · [Filter implementation](whole/ninth_replay.py#L196-L249)

## What is in the graph?

The expanded view parsed all 37,976 regular Java file occurrences in these 25 parent trees. All 330,920 declarations entered the ranking. There were 327,625 bound methods, 169 syntax diagnostics, zero unvisited call sites, 517,822 uncertain calls and 78,180 unbound variable accesses. A method can have a source span even when the compiler cannot resolve its dependencies.

The graphs contain 374,740 local declarations, 341,241 parameters, 109,968 instance fields and 56,337 static fields. Java static fields can hold shared data. Instance fields can carry state between calls on one object. Resolving a declaration alone cannot tell which object a read observed.

| Stage | Edited methods | Reports with at least one |
|---|---:|---:|
| Initial retrieval |41|22|
| Declaration found |55|25|
| Expression available |55|25|
| Unique candidate |55|25|
| Bounded values |22|12|
| Bounded with receivers |28|14|
| With receivers, no distance limit |29|15|
| Call links in either direction, no distance limit |49|24|
| Hard filter |24|13|

These distance rows are separate probes of the same graphs. The call walk can cross a common helper or test code and run in either direction. It does not establish a feasible call stack.

## The twelve paths without fields

The 28 stored receiver paths contain a local on seven paths, a parameter on 20, an instance field on 15 and a static field on one. These counts overlap. Twelve in six reports use no field, and all twelve have an argument or return edge. Nine of those twelve have an argument followed later by a return. That pattern needs a [call consistency check](consistent-walk.md). It can join two invocations of a common function. In particular, all nine field-free paths with a local or parameter carry this flag.

The six-edge path for CARBONDATA-2016 goes from the read of dataType at RestructureUtil line 293 through the parameter of isDecimal at DataTypes line 129. The result arrives at a different call at SortDataRows line 278. The path is real in the graph. That invocation cannot return a value to the other caller. Rejecting this witness alone leaves open whether another path reaches the same method. The remaining three unflagged field-free paths follow returns in HOP-4189, HOP-4489 and CARBONDATA-94. None proves the runtime input. Only one selected witness per reachable target is counted here.

## What survives exact return matching?

The [exhaustive return check](whole/RETURN-REPLAY.md) confirms all nine flags. None has a consistent alternative even with unlimited distance. A tenth invalid path includes storage. The three surviving field-free witnesses are two edges long for each of the two Hop reports and four for CARBONDATA-94. They demonstrate that calls can carry data without global variables. They establish possible routes, with no evidence of the value observed in the incident.

The [matched returns](whole/results/pm-returns/cases.csv) reduce receiver coverage from 14 reports to 12 at 24 steps and from 15 to 13 without a depth limit. Keeping the original frozen hits and adding every report with a matched unrestricted path gives at most 15 of 25. For the 14 distant reports defined below that bound is seven. Correcting a false route should affect trust in the route. Removing the method would also discard the possibility of delivery through an unobserved mechanism.

## Which reports can a better ranking recover?

| Previous test | Reports | Initial Top 10 | Hard Top 10 | Frozen policy Top 10 | Receiver reach without limit |
|---|---:|---:|---:|---:|---:|
| 15 |8|1|0|1|5|
| 16 |3|1|1|1|1|
| 17 |10|4|3|4|8|
| 18 |4|1|0|2|1|
| Combined |25|7|4|8|15|
| Outside files named by recognized frames |21|5|2|6|11|

This is a historical comparison of successive policies. The frozen score differs by intake and the reports have now been studied. The gains were OODT-7 and FOP-3129. The loss was CELEBORN-2248. The metric credits any edit, including reporting and formatting changes. See the [behavior review](seventeenth-review.md) for examples.

Keeping every frozen hit and rescuing every additional report with a receiver path would yield at most 17 of 25, or 13 of 21 outside recognized frame files. Starting from the initial ranking instead would give at most 18 and 14. Crediting any mixed call walk over the frozen results raises those optimistic counts to 24 and 20. These are bounds on interventions that leave all other rankings unchanged. They do not establish that the call walk can select a target, or that 80% is unattainable using other evidence.

## How much changes when adjacent methods are excluded?

Measure the minimum number of source call edges in either direction over every edit in a report. Retain reports where even the closest edit is at least three edges away or no edit is connected. The [distance audit](results/remote-depth.csv) uses the [two full graph traversals](whole/results/pm-frames/edits.csv) with the old and expanded stack observations. Keep the original ranking results fixed. This is a retrospective restriction like the [original distance study](remote-distance.md).

| Observations and restriction | Reports | Needed | Early retrieval | Retained by filter | Hard Top 10 | Frozen Top 10 | Frozen hit or receiver path | Frozen hit or mixed walk |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Original | 14 | 12 | 11 | 5 | 1 | 4 | 8 | 13 |
| Original, outside frame files | 13 | 11 | 10 | 4 | 0 | 3 | 7 | 12 |
| Expanded | 13 | 11 | 10 | 5 | 1 | 4 | 8 | 12 |
| Expanded, original outside-file criterion | 12 | 10 | 9 | 4 | 0 | 3 | 7 | 11 |

The original distant group has 27 edited methods, 18 retrieved, all 27 represented in the full pool and six retained by the hard filter. TUSCANY-1939 is the only report that leaves this subset. With 18 more observed methods, the minimum falls from seven steps to two. Method 8008 acquires a 21-edge data path while method 7689 is now two calls away. This illustrates two separate effects of recovering observations. Keep the full denominator of 25 for the original comparison.

## Replay

```sh
set -eo pipefail
perl atlas/remote_panel.pl | cmp - results/remote-panel.csv
perl atlas/remote_depth.pl | cmp - results/remote-depth.csv
prove atlas/remote_panel.t atlas/remote_depth.t
```
