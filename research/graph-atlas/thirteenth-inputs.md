# Thirteenth intake of Apache project histories

[History pins](thirteenth.json) · [Jira funnel](results/thirteenth-link.csv) · [Commit pairs](results/thirteenth-pairs.csv) · [Overlap](results/thirteenth-overlap.csv) · [Parent manifests](results/thirteenth-census.csv)

## Input checkpoint

The screen covers 17 additional Apache Jira projects with 6,234 fixed bugs. Of these, 263 have recognized log lines, 130 have a unique eligible commit-subject match, 129 pass the creation-time check and 91 have a modified production Java file. The file predicate excludes src/it. Four projects contribute zero pairs. The 91 pairs have distinct first parents, distinct parent trees and distinct fixes across 13 repositories. They contain 65,278 regular Java file occurrences including tests and examples. There are no nonregular Java entries. Each manifest commits to all paths and Git blob IDs. Verification of the file bytes and declaration coverage belongs to the compiler run.

The [overlap check](atlas/check_inputs.pl) replays the earlier 4,171 Atlas reports and checks key, repository, available Jira field digest and commit identities against them and the [peer catalogue](peer-ledger.md) of 9,066 reports including its 3,356-entry casebook. The log and changed-source comparisons use the available Atlas histories. The new pairs have no identity match to the prior ledgers. HTTPCLIENT-1498 and HTTPCORE-353 have the same normalized log token sequence across the two new repositories. Exclude both. No other cross-repository exact or normalized log match or shared modified production source blob was found. There are 89 clean reports and no internal repeats under the three recorded checks. Common upstream dependencies and project families can still correlate failures.

The 89 are an input population. Apply the [same strict off-stack eligibility](ninth-project.md) before exposing any new model ranks. Report the full group even if some cases have no value path. Keep eligible cases with incomplete graphs in the denominator. The target requires at least the ceiling of four fifths of the eligible count, with tied scores given their worst rank. An empty group provides no estimate. Report the subgroup where no edited Java filename stem appears in any raw stack frame separately.

## Replay

From graph-atlas use the [previous cache layout](twelfth-inputs.md) with thirteenth as the directory name. For metadata, single-branch bare clones filtered to omit blobs suffice if they contain the pinned commits and history. The history query uses commit IDs, parent IDs, commit times and subjects. It explicitly disables author mailmap loading. The TinkerPop partial clone otherwise emits an error about an absent mailmap blob. The complete pair and funnel tables were byte-identical with this change and stderr was empty.

```sh
perl atlas/link_inputs.pl "$W" thirteenth "$W/thirteenth-link.csv" > "$W/thirteenth-pairs.csv" &&
cmp results/thirteenth-link.csv "$W/thirteenth-link.csv" &&
cmp results/thirteenth-pairs.csv "$W/thirteenth-pairs.csv" &&
perl atlas/check_inputs.pl "$W" "$W/peer-hard-audit.csv" "$W/casebook-peer.txt" thirteenth > "$W/thirteenth-overlap.csv" &&
cmp results/thirteenth-overlap.csv "$W/thirteenth-overlap.csv" &&
perl atlas/project_census.pl "$W/thirteenth" 0 thirteenth > "$W/thirteenth-census.csv" &&
cmp results/thirteenth-census.csv "$W/thirteenth-census.csv"
```

Use the [cloud lab](ninth-project.md#replay-in-the-cloud) with complete source mirrors, Jira pages, the historical training cache and JDK 21. Only the reference prior reproduces historical selection. Run both complete graphs with the [initializer traversal](whole/COVERAGE.md), the extended log vocabulary and the new production mask. Preserve the earlier compiler classes. Freeze the eligibility manifest after the first group of commands.

```sh
export W RUN ATLAS_INTAKE=thirteenth PYTHONHASHSEED=0 LOKY_MAX_CPU_COUNT=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
python3 -Bm atlas.ninth "$W" fetch &&
python3 -Bm atlas.ninth "$W" projects &&
python3 -Bm atlas.ninth "$W" prior &&
perl atlas/ninth_gate.pl --thirteenth "$W/prospective-thirteenth" > "$W/thirteenth-intake.csv"
```

```sh
export WHOLE_CLASSES="$RUN/thirteenth-classes"
python3 -Bm atlas.variable_census "$W" build &&
python3 -Bm atlas.ninth_graph "$W" prior &&
python3 -Bm atlas.ninth_graph "$W" all &&
python3 -Bm atlas.ninth_score "$W" prior &&
python3 -Bm atlas.ninth_score "$W" all &&
python3 -Bm atlas.variable_census "$W" audit &&
perl atlas/ninth_gate.pl --thirteenth "$W/prospective-thirteenth" prior all > "$W/thirteenth-gate.csv"
```

Copy the eligibility, root counts, prior and all audits and summaries to whole/results/thirteenth as in the paired replay. Include [variable-census](whole/VARIABLES.md) with its controls, declaration counts and path witnesses. From whole run `python3 -B ninth_replay.py --thirteenth --extract "$W"` and then rerun without extraction. Retain the graph fingerprint and all coverage counters for every revision.
