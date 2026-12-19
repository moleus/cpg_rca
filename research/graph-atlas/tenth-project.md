# Tenth evaluation on previously unused Apache projects

This protocol is fixed before scoring. The previous [32-report result](ninth-results.md) motivates a test of the simple distance bonus on new projects. The primary contrast is **distance versus initialized**, with the original root policy, full pre-fix graphs, identical expanded method pools and worst ties. The threshold is the ceiling of four fifths of the eligible report count. A hit means at least one labeled method in the first ten. Report each project separately and retain every error. Do not select whichever variant does best as the primary endpoint.

## Provenance and overlap

[Repository pins](tenth.json) cover 12 additional Apache projects. The [linker](atlas/link_inputs.pl) found 3,391 fixed Jira bugs, 374 with a recognized log, 235 with one qualifying commit, 234 with a chronological match and 180 with modified production Java. [Counts by project](results/tenth-link.csv) retain DataFu with zero pairs. The [180 pairs](results/tenth-pairs.csv) cover 11 projects. Falcon contributes 93, so a pooled result can depend heavily on one project. All 180 parents, fixes, keys and Jira field digests are distinct within their own columns. Fifteen fixes also serve as later parents. No method is trained on any of these projects.

Rechecking the [peer catalogue](peer-ledger.md) and 3,500 earlier Atlas inputs found no shared project, key, revision in either role or available field digest. The [overlap ledger](results/tenth-overlap.csv) compares exact and normalized observed lines and modified pre-fix production blob IDs across the Atlas sets. JUDDI-306 repeats the same log evidence as four CXF reports. Exclude it from the comparable cohort of 179. Within Falcon, six reports repeat normalized evidence, including two with identical raw lines. Excluding them as well gives 173 before testing difficulty. No compared production blob repeats. The peer catalogue alone does not supply raw observations for every entry.

The [tree census](results/tenth-census.csv) covers every tracked Java entry at all 180 direct parents, 167,894 in total with zero nonregular Java entries. The [version check](results/tenth-versions.csv) has an earlier comparison ancestor for all 180. Only 45 parents have committer times at or before report creation. In 50 reports at least one modified production file differs or is missing at the comparison revision. These counts do not identify the deployed revision.

## Controls

The [eligibility ledger](whole/results/tenth/intake-gate.csv) assigns 41 reports from nine projects to the primary test. This fixes the threshold at 33 hits. They contain 45,727 tracked Java entries and 244 labels. The previous pool retrieved 202 labels and scored 12 hits. Rank zero denotes a missing candidate and counts as a miss.

The [independent relocation check](results/tenth-relocation.csv) verified 67 shifted frame lines in 21 reports against both sets of Git objects. In 53 the old coordinate still resolves uniquely but the text changed. In 15 the matching text has multiple copies in the parent. The primary subset has ten shifts across four reports, including eight misleading unique matches. Neither a line number nor a matching text snippet proves method identity across versions. See also [request context](project-requests.md).

Use the [same eligibility and inputs](ninth-project.md) with no retraining on ninth or tenth cases. Preserve the 200 historical prior rank checks. Retain all methods and unmatched prior rows. Keep missing and unresolved cases in the intake. Also report unique, outside-frame-file, and per-project results. Compare the earlier combined rule, the wider root list, deep reachability and hard filtering as controls. The [pre-report history experiment](project-history.md) is a separate secondary analysis. No raw ticket, modified path, patch text or review label may enter the predictors. Repository activity and unmodified pre-fix sources are available as described in the earlier protocol. See the [completed primary results](tenth-results.md) and [exploratory element paths](project-elements.md).

## Replay

[Manual patch review](tenth-review.md) covers every primary report. These annotations and changed class names are for evaluation only.

From the atlas directory use the earlier [cache layout](ninth-inputs.md#replay) and the [cloud build prerequisites](ninth-project.md#replay-in-the-cloud). Set W and RUN to absolute directories. The linked report pages live under W/tenth/jira and bare mirrors under W/tenth. Git metadata suffices for the census and overlap checks. Full mirrors are required for compiler and history runs.

```sh
perl atlas/link_inputs.pl "$W" tenth "$W/tenth-link.csv" > "$W/tenth-pairs.csv" &&
diff -u results/tenth-link.csv "$W/tenth-link.csv" &&
diff -u results/tenth-pairs.csv "$W/tenth-pairs.csv"
perl atlas/check_inputs.pl "$W" "$W/peer-hard-audit.csv" "$W/casebook-peer.txt" tenth > "$W/tenth-overlap.csv" &&
diff -u results/tenth-overlap.csv "$W/tenth-overlap.csv"
perl atlas/project_census.pl "$W/tenth" 0 tenth > "$W/tenth-census.csv" &&
diff -u results/tenth-census.csv "$W/tenth-census.csv"
perl atlas/project_versions.pl "$W" 90 tenth > "$W/tenth-versions.csv" &&
diff -u results/tenth-versions.csv "$W/tenth-versions.csv"
```

The following commands run on the cloud host. The dedicated output directory is W/prospective-tenth. The default without ATLAS_INTAKE remains the ninth experiment. Keep RUN/classes from the matching build or rebuild with sh whole/build.sh. The prior reuses the historical slice only as an input to its old scores. Both new compiler passes read the entire project. A matching census cannot certify the completeness of expression edges.

```sh
export W RUN ATLAS_INTAKE=tenth PYTHONHASHSEED=0 LOKY_MAX_CPU_COUNT=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
python3 -Bm atlas.ninth "$W" fetch &&
python3 -Bm atlas.ninth "$W" projects &&
python3 -Bm atlas.ninth "$W" prior &&
python3 -Bm atlas.ninth_graph "$W" prior &&
python3 -Bm atlas.ninth_graph "$W" all &&
python3 -Bm atlas.ninth_score "$W" prior &&
python3 -Bm atlas.ninth_score "$W" all &&
perl atlas/ninth_gate.pl --tenth "$W/prospective-tenth" prior all > "$W/tenth-gate.csv"
mkdir -p whole/results/tenth &&
cp "$W"/prospective-tenth/eligibility.csv "$W"/prospective-tenth/root-counts.csv "$W"/prospective-tenth/*-audit.csv "$W"/prospective-tenth/*-summary.csv whole/results/tenth/ &&
(cd whole && python3 -B ninth_replay.py --tenth --extract "$W") &&
perl atlas/ninth_gate.pl --tenth whole/results/tenth prior all | cmp - "$W/tenth-gate.csv"
python3 -Bm atlas.project_history "$W" > "$W/tenth-history.csv"
```

The root ledger counts the original observations from each archived input separately from the graph worker. Tenth alignment and wrong-line counts stay blank until there is an independent frame comparison.
