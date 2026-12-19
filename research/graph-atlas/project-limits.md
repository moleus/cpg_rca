# Which fixes could a path bonus recover?

For a frozen prior and a fixed set of roots, take the union of prior Top-10 hits and reports with a reached target. This generous bound preserves all old hits and assumes perfect selection of reached targets. It applies to reranking by **nonnegative increments only on reached methods**, with existing competitors retained. It does not bound a different input, a new relation or a model that can penalize high-ranked distractors. Zero distance alone is excluded, as in the actual replay.

The [ledger](results/project-limits.csv) distinguishes reached targets already in the frozen pool (cap_pool) from any unambiguous declaration (cap_all). Added methods may have no prior. The calculation deliberately ignores any losses caused by enlarged ties. The soft column measures the fixed distance bonus on the original pool. The median is an estimate across reports of the fraction of earlier candidates with a path. Missing cases stop the calculation. The extra rows cover only the [separate eighth replay](whole/EXTENDED.md).

## Eighth development cases

| Route | Cases reached | Prior hits with no eligible path | Optimistic pool | Optimistic all | Actual soft |
|---|---:|---:|---:|---:|---:|
| Logs only | 6 | 6 | 12 | 12 | 8 |
| Values, unlimited | 8 | 6 | 14 | 14 | 8 |
| Receiver, 24 steps | 9 | 5 | 14 | 14 | 8 |
| Receiver, unlimited | 14 | 4 | 17 | 18 | 8 |
| Matched calls, 24 steps | 8 | 5 | 13 | 13 | 8 |
| Calls in either direction | 26 | 0 | 24 | 26 | 8 |

Reaching 80% requires 23 reports. Among the five extra cases with no depth limit, CAY-1050 was already a hit and SQOOP-2779 has no eligible target in the old pool. The other three are genuine opportunities on the old pool. A receiver-only bonus cannot meet the threshold even if every opportunity converts. The undirected call search has the opposite problem. It covers 296,019 declarations and 47,345 old candidates. Its estimated median coverage within a report is 84.9%. Connectivity alone leaves many plausible choices.

## Which revision did the logs come from?

The [version audit](results/project-versions.csv) compares the direct pre-fix parent to the first commit along its first-parent history with committer time at or before Jira creation. This is a sensitivity check. The deployed binary, branch, issue edit history and actual incident time are unknown. All 556 issue field digests and direct parents were verified. All 255 available earlier [chronology checks](results/drift.csv) matched, including missing ancestors.

| Check | Historical strict | Ninth intake |
|---|---:|---:|
| Reports | 341 | 215 |
| Parent timestamp no later than report creation | 67 | 36 |
| Fix author timestamp earlier than report creation | 5 | 6 |
| First-parent comparison available | 337 | 215 |
| Every modified production Java file byte-identical across those snapshots | 238 | 147 |
| At least one such file changed or absent | 99 | 68 |
| No identical file among those modified, comparison available | 71 | 50 |

In 130 of the 337 comparable historical reports, some file containing a potential logger or frame root changed or was absent. The two sets of files overlap. A changed file may still contain the same method at the same lines. Conversely, an identical tracked file cannot establish that the same build ran. FLUME-286, FLUME-515, FLUME-71 and CXF-1148 have no comparison ancestor. Their files remain unknown. Root columns are blank for the ninth intake, which has a separate observation pipeline. No date, ancestor or modified path from this audit enters the scores.

## Reproduction

Run from the atlas with the [mirrors and Jira pages](ninth-inputs.md#replay) under W. For the limits calculation, pass the matching rank files for every verified issue in the gate ledger. The script reconciles the repeated model columns from the extra build, catches substituted denominators and rejects recovered hits without an eligible path.

```sh
perl atlas/project_versions.pl "$W" > "$W/versions.csv" &&
diff -u results/project-versions.csv "$W/versions.csv"
perl atlas/project_limits.pl results/project-gate.csv whole/results/new-extra-ranks.csv whole/results/new-ranks.csv > "$W/limits.csv" &&
diff -u results/project-limits.csv "$W/limits.csv"
```
