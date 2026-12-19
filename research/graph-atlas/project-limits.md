# Which fixes could a path bonus recover?

For a frozen prior and a fixed set of roots, take the union of prior Top-10 hits and reports with a reached target. This generous bound preserves all old hits and assumes perfect selection of reached targets. It applies to reranking by **nonnegative increments only on reached methods**, with existing competitors retained. It does not bound a different input, a new relation or a model that can penalize high-ranked distractors. Zero distance alone is excluded, as in the actual replay.

The [ledger](results/project-limits.csv) distinguishes reached targets already in the frozen pool (cap_pool) from any unambiguous declaration (cap_all). Added methods may have no prior. The calculation deliberately ignores any losses caused by enlarged ties. The soft column measures the fixed distance bonus on the original pool. The median is an estimate across reports of the fraction of earlier candidates with a path. Missing cases stop the calculation. The extra rows cover only the [separate eighth replay](whole/EXTENDED.md).

## All 341 historical reports

The full source replay matches 1,255 targets. The fixed initializer has 100 hits. Reaching 80% would require 273. The following comparisons use the existing observation methods and a 24-edge budget. The soft control remains on the original pool.

| Route | Reached reports | Prior hits with no eligible path | Optimistic pool | Optimistic all | Actual soft |
|---|---:|---:|---:|---:|---:|
| Logs only | 73 | 73 | 140 | 146 | 97 |
| Values | 139 | 58 | 188 | 197 | 98 |
| Receiver | 165 | 50 | 203 | 215 | 97 |
| Every call and throw in the observed methods | 188 | 42 | 212 | 230 | 97 |
| Calls in either direction | 319 | 9 | 297 | 328 | 96 |

The previous selection reached a receiver target in 43 reports. Full trees recover many routes, yet even a perfect promotion rule restricted to the new receiver paths falls short. Broadening to undirected calls covers 4,735,013 method records. The estimated median within-report fraction of the historical pool reached is 86.3%. Such paths often fail to distinguish candidates. Among the [135 reports outside the other catalogue](peer-ledger.md), receiver promotion could cover at most 84 even with all declarations. The threshold is 108. These are development diagnostics. None is a universal ceiling for static RCA.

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

### When a stack frame still matches the wrong line

The [paired frame analysis](whole/VERSIONS.md) examines 3,324 projected triples across all 215 new reports. The two snapshots uniquely identify a method at the reported line for 741 triples. Of these, 94 point at different text within the same file. A narrower check finds 74 shifts where the original method bytes still exist at another offset. In 25 cases the old location ceased to match uniquely. In 49 cases across 28 reports the old location still matches a method uniquely but points at different text.

An [independent Git replay](atlas/check_relocation.pl) verifies the revision pairs against both prior ledgers, loads the blobs from the other set of mirrors and compares the lines directly. All 74 shifted lines match at the transferred offset, ignoring only the line terminator. In 11 cases the same text occurs more than once in the destination file, including nine of the 49 misleading unique matches. Matching line text alone would leave these ambiguous. The [ledger](results/ninth-relocation.csv) includes hashes at the original and stale positions and counts all identical destination lines. This checks the published displacements, without independently parsing the methods or claiming the earlier snapshot ran.

## Reproduction

Run from the atlas with the [mirrors and Jira pages](ninth-inputs.md#replay) under W. For the limits calculation, pass the matching rank files for every verified issue in the gate ledger. The script reconciles the repeated model columns from the extra build, catches substituted denominators and rejects recovered hits without an eligible path.

```sh
perl atlas/project_versions.pl "$W" > "$W/versions.csv" &&
diff -u results/project-versions.csv "$W/versions.csv"
perl atlas/check_relocation.pl "$W" > "$W/relocation.csv" &&
diff -u results/ninth-relocation.csv "$W/relocation.csv"
perl atlas/project_limits.pl results/project-gate.csv whole/results/new-extra-ranks.csv whole/results/new-ranks.csv whole/results/past-ranks.csv > "$W/limits.csv" &&
diff -u results/project-limits.csv "$W/limits.csv"
```
