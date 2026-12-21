# Twelfth Apache intake for an off-stack test

**[Correction](archive-overlap.md)**. Phoenix overlaps the original archive. Treat this as a historical comparison. Replay requires the exact published pairs.

[History pins](twelfth.json) · [Intake funnel](results/twelfth-link.csv) · [Commit pairs](results/twelfth-pairs.csv) · [Overlap](results/twelfth-overlap.csv) · [Java manifests](results/twelfth-census.csv)

## Input freeze

Fourteen public Jira projects and their pinned Apache histories were selected before running the baseline. Of 5,698 fixed bugs, 497 contained a recognized log, 250 had an unambiguous commit-subject match in the declared mirror, all 250 passed the creation-time check and 178 changed an existing production Java file. Commons Net, Commons Pool and RocketMQ contributed no qualifying pair. All others stay in the primary intake, even when their observations or matches later fail.

These 178 pairs come from 11 repositories and have 178 distinct parents, fixes and parent trees. Full tree enumeration found 140,305 regular Java file occurrences including tests and examples. None was nonregular. Phoenix contributes 110,385 of the occurrences and 68 reports. Show sensitivity excluding Phoenix and also excluding the whole Phoenix family, including Omid and Tephra. Maven plugin repositories are separate histories but may share dependencies with Maven and Surefire. Report non-Maven sensitivity excluding MASSEMBLY, MCOMPILER, MRELEASE, MSHADE and MTOMCAT. Project disjointness does not guarantee independent events.

The [overlap audit](atlas/check_inputs.pl) rechecked all 3,993 historical Atlas rows, the [peer catalogue and casebook](peer-ledger.md). Issue keys, repositories, parent/fix IDs and available issue-field digests were disjoint from those particular ledgers. The check omitted the original archives. The comparison of observed messages and old production blob IDs only covers inputs with those records in Atlas. No old production blob matched across projects. Three reports repeat a cross-project symptom.

* MRELEASE-663 matches FELIX-3117 exactly.
* PHOENIX-5533 matches seven earlier reports after normalization.
* PHOENIX-2542 matches three earlier reports after normalization.

Exclude those three from the historical endpoint. Of 175 clean reports, CONTINUUM-1217 and CONTINUUM-1814 repeat a message within the project. Exclude both from the sensitivity group of 173 before applying the difficulty criteria.

## Endpoint

Apply the same [eligibility criteria](ninth-project.md) as before. Require all labels outside prior stack methods as well as a strict remote classification. Publish the exact eligibility manifest before new ranking. Keep every accepted issue in the denominator, even when graph construction fails. Report the subset outside the broader set of frame files, project-specific counts and duplicate checks. Require the best changed method to rank at most ten with worst ties. The target is the ceiling of four fifths of all primary reports. Report the all-method prior, distance and hard filter as controls. A different score requires a separate protocol published before looking at ranks. Do not select among controls on these data.

## Reproduction

Use the [previous input layout](eleventh-inputs.md) with W/twelfth, its pinned Git histories and Jira pages. The [pair extractor](atlas/link_inputs.pl) checks page coverage. Rerunning these commands in the cloud must reproduce the four input tables. Mirrored commit/tree metadata suffices for the census. Building the graph requires the complete source blobs.

```sh
perl atlas/link_inputs.pl "$W" twelfth "$W/twelfth-link.csv" > "$W/twelfth-pairs.csv" &&
cmp results/twelfth-link.csv "$W/twelfth-link.csv" &&
cmp results/twelfth-pairs.csv "$W/twelfth-pairs.csv" &&
perl atlas/check_inputs.pl --historical "$W" "$W/peer-hard-audit.csv" "$W/casebook-peer.txt" twelfth > "$W/twelfth-overlap.csv" &&
cmp results/twelfth-overlap.csv "$W/twelfth-overlap.csv" &&
perl atlas/project_census.pl "$W/twelfth" 0 twelfth > "$W/twelfth-census.csv" &&
cmp results/twelfth-census.csv "$W/twelfth-census.csv"
```

With the [cloud lab](ninth-project.md#replay-in-the-cloud), execute the following from the atlas directory. The old selection limits reproduce historical priors only. Both graph runs include all Java files and preserve unmatched prior candidates as well as all declarations. In a separate checkpoint run the full [paired replay](whole/ninth_replay.py) against both sets of matrices.

```sh
export W RUN ATLAS_INTAKE=twelfth PYTHONHASHSEED=0 LOKY_MAX_CPU_COUNT=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
python3 -Bm atlas.ninth "$W" fetch &&
python3 -Bm atlas.ninth "$W" projects &&
python3 -Bm atlas.ninth "$W" prior &&
perl atlas/ninth_gate.pl --twelfth "$W/prospective-twelfth" > "$W/twelfth-intake.csv"
python3 -Bm atlas.ninth_graph "$W" prior &&
python3 -Bm atlas.ninth_graph "$W" all &&
python3 -Bm atlas.ninth_score "$W" prior &&
python3 -Bm atlas.ninth_score "$W" all &&
perl atlas/ninth_gate.pl --twelfth "$W/prospective-twelfth" prior all > "$W/twelfth-gate.csv"
```
