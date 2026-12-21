# Prospective test of three compiler diagnostics

## Registration before collecting reports

The [eleven fixed revisions](seventeenth.json) cover CarbonData, Commons Compress, Commons IO, cTAKES, Eagle, Edgent, EventMesh, Horn, Metron, S4 and Slider. Use the canonical Apache repository names, including the retired projects. These are a convenience sample of projects with Java sources in the public Apache Jira directory. Languages outside Java are a coverage limitation, particularly in mixed-language projects. No file count cutoff applies. Retain every project in the accounting even when there are no eligible reports.

[Check all pins](atlas/check_pins.pl) against every earlier pin since the reserve cohort, including empty projects, the 4,846 historical pairs, the [three original archives](archive-overlap.md), the 9,066-report peer catalogue and the 3,356-report casebook. Reject previously seen prefixes, repositories or revisions. Recheck each selected pair with the extended [overlap audit](atlas/check_inputs.pl), including earlier message and blob fingerprints where available. Shared libraries and upstream projects can still recur.

Use the [previous sampling procedure](sixteenth-inputs.md) on all fixed Jira bugs. Apply the same chronological link and existing production file rules. Enumerate and check the full Git tree for every selected parent. Build both views over every Java file, including tests and examples. Count missing labels, declaration, expression and mapping gaps, roots and positive-length paths separately. Keep every candidate. A missing graph, unresolved observation or failing prediction cannot justify silently dropping a report.

Use the same primary mask of clean, strict, remote reports with no edited method in recognized frames. The success condition is any uniquely mapped edited method at worst-tie rank 1 to 10. Keep misses in the denominator. The target requires at least four hits per five reports, rounding the required count up. Report the duplicate-free and outside-frame-file restrictions separately. An empty set supplies no estimate. A small successful cohort would require replication.

## Locked ranking

**Primary score** is the production-only `union` arm of [the diagnostic rules](whole/DIAGNOSTIC-RULES.md) applied to intake 16's registered ordering. Use [the frozen code](https://github.com/moleus/cpg_rca/tree/4d7524c729c3be5256e5f3980f1f8797628936e1/research/graph-atlas) and [input and scoring digests](results/seventeenth-lock.sha256). Permit only wave-specific loading, cache and orchestration adaptations. Never feed an issue key, prose, issue title, patch, label or test outcome into scoring.

1. Compute the existing initialization and transfer fusion, then apply the recovered error tier without distance preference using the four permitted observation channels.
2. Run the fixed [screen and tier functions](atlas/diagnostic_rules.py). If there is a trigger, analyze all sources with [the compiler pass](whole/DiagnosticRules.java) and reconcile the method inventory. If there is no trigger, keep the full base order.
3. Rank by the maximum production mark, then the unchanged registered ordering, preserving ties. Record ambiguity and the number of promoted methods. Compare with initialization, fusion, the previous registered score and the three single-rule variants. No model selection or threshold changes based on these results.

Freeze eligibility before predicting and publish prediction receipts before comparison to edits. Record any visibility of prior ranks during stage audits. Report partial acquisition, compiler errors and failed replays explicitly. Publish checks and negative outcomes. Retain the rule-development examples and the 240 earlier reports as historical diagnostics.

## Preflight

From this directory, W holds the [peer projections](peer-ledger.md#replay-the-audit). Keep raw issue pages and source blobs outside Git.

```sh
shasum -a 256 -c results/seventeenth-lock.sha256 &&
perl atlas/check_pins.pl seventeenth.json "$W/peer-hard-audit.csv" "$W/casebook-peer.txt"
```
