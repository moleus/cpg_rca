# How independent are the Apache results?

**42 out of 135 strict cases** from 26 projects outside the peer catalogue had a first-time method hit in ten (estimated 31.1%). The target would require 108. In the [full first-time ledger](results/through-eight.csv) each issue was scored on a project outside the training set for that freeze. Some of these data were subsequently shared. The 135 are a sensitivity subset of the 341, never additional trials.

## Two different comparisons

The [peer branch](https://github.com/moleus/cpg_rca/tree/61aee5224dc357846c9017a79742b81e2ff782aa/research/rca-evidence) has both a 9,066-report [catalogue](https://github.com/moleus/cpg_rca/tree/61aee5224dc357846c9017a79742b81e2ff782aa/research/rca-evidence/hard) and a 3,356-report [casebook](https://github.com/moleus/cpg_rca/tree/61aee5224dc357846c9017a79742b81e2ff782aa/research/rca-evidence/advisor). Every one of our 1,858 shared inputs agrees exactly on issue, repository, parent, fix and SHA-256 of the selected Jira fields. Of these, 653 were in the peer casebook. The other 1,205 are the complete section labeled atlas in the catalogue. Matching issue IDs alone would obscure this direction of reuse.

| Atlas inputs | Reports | In catalogue | Marked atlas | In casebook |
|---|---:|---:|---:|---:|
| Initial external replication | 787 | 787 | 134 | 653 |
| Second through fourth evaluations | 1,071 | 1,071 | 1,071 | 0 |
| Fifth through eighth evaluations | 824 | 0 | 0 | 0 |

The [join](atlas/peer_ledger.awk) also checks for shared repositories, digests and parent or fix objects when the issue key differs and is absent from the catalogue. None occurred in the 824. This complements the [symptom and source checks](remote-replay.md#eighth-population). It cannot detect every downstream fork, similar change or reused report in another corpus.

## Is the quality catalogue another independent test?

The [5,165-entry index](https://github.com/moleus/cpg_rca/blob/61aee5224dc357846c9017a79742b81e2ff782aa/research/rca-evidence/quality/catalog.csv) is already in the 9,066. The [component check](results/peer-components.csv) reconstructs all rows from pinned sources and checks repository, issue, parent, fix and report field digest. Exactly 4,791 rows match the earlier Deep index and 374 come from Atlas's third intake. The other parts of the 9,066 are 3,676 frame-only records and 225 from Atlas's fourth intake. The peer file named `atlas_reserve.csv` is byte-identical to [fourth-pairs.csv](results/fourth-pairs.csv).

The 3,356 casebook keys match the scored section exactly. Among the 5,165, 1,633 also occur in our linked panels through intake 20. The 225 shared fourth-intake cases bring the total to 1,858, unchanged after adding later cohorts. No later panel is enlarged by treating a second copy as new evidence.

## First-time method localization

All predictions below come from the [recorded ranking for each wave](results/through-eight.csv), with the common frame exclusions. No ranking was fitted for this comparison. The projected scores reflect the changing models and the changing mix of cases.

| Relation to catalogue | Projects | Reports | Missing target | Ranked below ten | Hits | Substantive hits |
|---|---:|---:|---:|---:|---:|---:|
| Shared, section atlas | 15 | 206 | 36 | 131 | 39 | 39 |
| Disjoint | 26 | 135 | 12 | 81 | 42 | 41 |
| Disjoint and outside all recognized frame files | 25 | 113 | 12 | 65 | 36 | 35 |
| All first-time evaluations | 41 | 341 | 48 | 212 | 81 | 80 |

[Counts by project group and mechanism](results/peer-ledger.csv) show substantial variation in the disjoint set. Validation and configuration had 15/32 hits, conversion and schema 11/34, lifecycle 6/17, build dependencies 2/20 and checkpoint state 1/14. For build dependencies every report had a retrieved method. Eighteen ranked too low. For conversion and schema five had no retrieved method and eighteen ranked too low. A mechanism group is a retrospective reading of the defect, unavailable to the predictor.

## What requiring a path would remove

This is a **separate diagnostic replay** of the initialized model, with the progression of historical training sets described in the [protocol](receivers-protocol.md). The same 135 reports give 45 hits on replay. The model was designed with earlier results available. Keep 42 as the first-time count.

| First obstacle in the replay | Cases | Hits before applying a path filter |
|---|---:|---:|
| No target retrieved | 12 | 0 |
| Retrieved, source file omitted | 70 | 10 |
| File present, no target path even with broad roots | 31 | 23 |
| Path only after extending edges or roots | 10 | 5 |
| Receiver path already present | 12 | 7 |

[Per-group results](results/path-policy.csv) show that a required path to the target would remove correct answers in 33 of the 45 hits. Even perfect ordering after that filter could succeed on at most the 22 reports with a path. If instead a reranker can only increase scores of reached methods and otherwise leaves scores intact, even perfect promotion while protecting all existing hits could cover at most 55 of 135. The union counts each overlapping case once. Neither ceiling applies to a different graph or independent observations.

With the current ordering, [adding up to 40 files](file-budget.md) would bring a retrieved target's source into scope or preserve an existing hit on 101 of 135. For checkpoint state the corresponding number is 8 of 14. For conversion and schema it is 23 of 34. Even this generous assumption leaves these groups below their 80% thresholds. Availability alone supplies no method-level evidence.

## Can other methods in the same file help?

The [fixed file-context experiment](file-context.md) reused the candidate and feature cache. The combined transfer of directed data links and direct test calls from other methods in the same omitted file changed 73 target ranks in this disjoint subset. It gained zero hits and lost zero. The only two losses across all 341 were TEZ-203 and FLUME-1112 in the shared group. No transfer rule was promoted to the primary model.

The minimum extra-file budget in the [replay table](results/path-policy.csv) is the smallest fixed cap that makes at least one retrieved target available in 80% of a group. A blank means even adding every eligible file falls short. The target count includes all retrieval failures. Reading the same order of additional files at a cap of 120 gives the following retrospective results.

| Group outside the peer catalogue | Available at +120 | Required | First sufficient cap |
|---|---:|---:|---:|
| All | 115/135 | 108 | 71 |
| Validation and configuration | 28/32 | 26 | 17 |
| Conversion and schema | 27/34 | 28 | 166 |
| Build dependencies | 20/20 | 16 | 27 |
| Lifecycle | 13/17 | 14 | 131 |
| Checkpoint state | 11/14 | 12 | 146 |
| Concurrency | 2/3 | 3 | Unreachable |

These are retrospective order statistics. They would be unsuitable as per-incident settings because the mechanism and target are unknown when scoring. The common cap of 120 across the separate earlier and eighth cohorts falls short for several individual classes. A data-flow study must measure paths and ranks after actual compilation to test the benefit.

## Replay the audit

Run from research/graph-atlas with a scratch W and Git history containing the pinned peer revision. Only fixed, unquoted columns are projected. The checks reject incomplete inputs, duplicate cases, a changed parent, fix or report digest, inconsistent eligibility or impossible path counts.

```sh
git fetch origin research/rca-evidence-2026-12-19
peer=61aee5224dc357846c9017a79742b81e2ff782aa
mkdir -p "$W"
git show "$peer:research/rca-evidence/hard/catalogue.csv.gz" |
    gzip -dc | cut -d, -f1-3,23,24,111 > "$W/peer-hard-audit.csv"
git show "$peer:research/rca-evidence/advisor/casebook.csv" |
    cut -d, -f1,2 > "$W/casebook-peer.txt"
git show "$peer:research/rca-evidence/deep/catalog.csv" > "$W/atlas-deep-39.csv"
git show "$peer:research/rca-evidence/quality/catalog.csv" > "$W/atlas-quality-39.csv"
git show "$peer:research/rca-evidence/quality/excluded_frames.csv" > "$W/atlas-excluded-39.csv"
git show "$peer:research/rca-evidence/quality/atlas_reserve.csv" > "$W/atlas-reserve-39.csv"
cmp "$W/atlas-reserve-39.csv" results/fourth-pairs.csv
perl atlas/peer_components.pl "$W" | cmp - results/peer-components.csv
awk -f atlas/peer_ledger.awk "$W/peer-hard-audit.csv" "$W/casebook-peer.txt" results/external-pairs.csv results/reserve-pairs.csv results/next-pairs.csv results/fourth-pairs.csv results/fifth-pairs.csv results/sixth-pairs.csv results/seventh-pairs.csv results/eighth-pairs.csv results/through-eight.csv | diff -u results/peer-ledger.csv -
awk -f atlas/path_policy.awk "$W/peer-hard-audit.csv" results/through-eight.csv results/file-context-past.csv results/file-context-new.csv results/file-budget-past.csv results/file-budget-new.csv | diff -u results/path-policy.csv -
```
