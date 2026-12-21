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

## Collection result

The [registration](https://github.com/moleus/cpg_rca/commit/1bdb95b31b89844d17a63740e25e7a29e44e5aff) precedes downloading the 14 Jira pages. The [screen](results/seventeenth-link.csv) retains every project, including EventMesh and Metron with no matching fixed bugs. Of 3,325 fixed reports, 222 have recognizable log evidence. A single eligible commit is linked to 115. All 115 satisfy the time check. Modifications to existing production Java files leave [81 pairs](results/seventeenth-pairs.csv). All pairs, parents and trees are distinct.

| Repository | Parents | Regular Java paths |
| --- | ---: | ---: |
| CarbonData | 32 | 33,549 |
| Commons Compress | 2 | 396 |
| Eagle | 18 | 27,952 |
| Slider | 29 | 12,516 |
| Total | 81 | 74,413 |

The [tree inventory](results/seventeenth-census.csv) includes tests and examples. No tree has a link, submodule or nonregular Java entry. A complete inventory specifies the required inputs. Source byte verification and graph construction are separate checks. The first observation command failed because it expected the published inventory path. The recipe below checks that dependency before extracting observations. Both completed passes agree on all seven tables.

The [historical check](results/seventeenth-overlap.csv) verifies the archive, peer and prior identities. All 4,819 earlier fingerprint rows are unchanged after adding the 27 from intake 16. The resulting 4,846-row ledger has SHA-256 `27a7ed1eb7756f805618d49f8b0b099b157c2b5631be151ee9e76f1173896180`. None of the 190 per-report production source fingerprints matches an earlier record. CARBONDATA-1781 has a normalized symptom in common with AVRO-2817 and three HDDS reports. This leaves 80 clean reports. Another five have within-project normalized repeats, leaving 75 before applying the difficulty criteria to the unique subset.

The [observations](results/seventeenth-observations.csv) contain 430 log lines. In 36 reports only one line survives. Three reports have repeated [opaque identifiers](results/seventeenth-opaque.csv), all in CarbonData. No recognized identifier repeats at distinct absolute timestamps. This provides no basis for discarding methods based on event ordering.

## Replay the selection

Check the [page fingerprints](results/seventeenth-cohort.csv) before linking. The prior history extension needs the Jira pages and pinned Git trees for intakes 15 and 16 as described in [the previous recipe](sixteenth-inputs.md#recheck-the-collection). Use fresh history output paths. The history writer refuses to replace an existing extension.

```sh
set -eo pipefail
D="$W/seventeenth"
mkdir -p "$D"
( echo prefix,issues,pages,fields_sha256
  perl atlas/intake_pages.pl "$D" $(jq -r 'keys[]' seventeenth.json)
) > "$D/check-cohort"
cmp "$D/check-cohort" results/seventeenth-cohort.csv
perl atlas/pin_trees.pl "$D" seventeenth.json > "$D/pins.log"
perl atlas/check_pins.pl seventeenth.json "$W/peer-hard-audit.csv" "$W/casebook-peer.txt" | cmp - "$D/pins.log"
perl atlas/link_inputs.pl "$W" seventeenth "$D/check-link" > "$D/check-pairs"
cmp "$D/check-pairs" results/seventeenth-pairs.csv
perl atlas/project_census.pl "$D" 0.06 seventeenth > "$D/check-census"
cmp "$D/check-census" results/seventeenth-census.csv
perl atlas/check_inputs.pl --reuse results/fifteenth-history.csv --extend "$D/h16" "$W" "$W/peer-hard-audit.csv" "$W/casebook-peer.txt" fifteenth | cmp - results/fifteenth-overlap.csv
perl atlas/check_inputs.pl --reuse "$D/h16" --extend "$D/h17" "$W" "$W/peer-hard-audit.csv" "$W/casebook-peer.txt" sixteenth | cmp - results/sixteenth-overlap.csv
shasum -a 256 "$D/h17"
perl atlas/check_inputs.pl --reuse "$D/h17" "$W" "$W/peer-hard-audit.csv" "$W/casebook-peer.txt" seventeenth > "$D/check-overlap"
perl atlas/project_observations.pl --seventeenth "$W" 90 > "$D/check-observations"
perl atlas/project_observations.pl --seventeenth "$W" 90 --opaque > "$D/check-opaque"
for t in link overlap observations opaque; do
  cmp "$D/check-$t" "results/seventeenth-$t.csv"
done
ARCHIVE_INPUTS="$W" prove atlas/seventeenth_inputs.t
```
