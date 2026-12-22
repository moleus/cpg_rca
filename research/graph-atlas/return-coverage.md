# Which data paths survive the return check?

Across the 228 historical reports, 25 have a consistent path to an edited method only after the search looks beyond the first stored path. Of those 25, 21 were outside the registered Top 10. A conservative search should retain the alternatives and keep the original candidate pool.

This joins the observations used when ranking, before any extra frame recovery, with [all 1,051 edits](results/consistent-targets.csv) from [the line audit](line-ceiling.md). It checks graph identity, method counts, original distances at both depths and the overlap split. The ten development reports (24 edits) are included for reproducibility and excluded from every number below. Shared means overlap with the original archive projects. Disjoint historical projects remain retrospective.

## Method coverage

Of 1,027 target methods, 384 have a positive receiver-inclusive data path. At 235 targets a selected path crossed from one invocation to another when returning. For 103 of those, a different path passes the [return check](consistent-walk.md). Sixteen alternatives are just as short as the rejected path, including method 3707 in HAMA-973 at distance 22. For 132, the search found no consistent path. In total 252 methods remain reachable.

Of the 82 mismatches within 24 edges, 13 have an alternative within that distance and 28 have one only beyond it. The other 41 have none in this graph. For example, method 6815 in BROOKLYN-120 goes from seven edges to 44. A depth limit changes the answer even with every file present.

## Report coverage

Count a report once for any edited method, under the same channel and graph. The last three columns keep every baseline hit and let an oracle promote one reachable edit on each missed report.

| Group | N | Base hits | Any path | First passes | Search all | Search to 24 | Base or any | Base or first | Base or search |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| All | 228 | 75 | 128 | 78 | 103 | 74 | 159 | 118 | 139 |
| Disjoint | 157 | 53 | 77 | 47 | 59 | 47 | 101 | 78 | 87 |
| Shared | 71 | 22 | 51 | 31 | 44 | 27 | 58 | 40 | 52 |

Even the optimistic 139 falls short of 183. On disjoint projects the corresponding ceiling is 87 with 126 required. An algorithm using other evidence can exceed these bounds. This result rules out depending on this data path alone to fix the baseline misses. Storage edges can join different instances, a reachable operand can be ignored by the callee and the executing thread remains unknown.

## Reproduction

From this directory, the [audit](atlas/consistent_targets.pl) reads channels 1 and 3 of the [earlier replay](whole/ALTERNATIVES.md) and original and consistent rows of the [later replay](whole/RETURN-REPLAY.md). It uses the pre-expansion graphs for both. Distances of -1 mean no path in that view.

```sh
set -eo pipefail
perl atlas/consistent_targets.pl | cmp - results/consistent-targets.csv
prove atlas/consistent_targets.t
```
