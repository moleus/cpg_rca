# Eleventh Apache intake

[Git pins](eleventh.json) · [Jira funnel](results/eleventh-link.csv) · [Commit pairs](results/eleventh-pairs.csv) · [Overlap](results/eleventh-overlap.csv) · [Parent manifests](results/eleventh-census.csv)

## Input audit before scoring

Of 9,540 public fixed bugs in eleven Jira projects, 747 had a recognized log, 391 had a unique eligible commit link, all 391 passed the creation-time check, and 313 had a modified production Java file. Ten repositories supplied these pairs. Pivot had no eligible commit link. An additional Metron history at 1252573eab087e87fb2938f8651c5b0b393aca9e returned zero Jira records on two fixed-bug queries, so there is no corresponding input in the file. The project keys for Roller and ManifoldCF are ROL and CONNECTORS, verified against commit subjects and Jira. QPID is linked to the broker-j mirror only.

The [same checks](ninth-inputs.md) replay all 3,680 previous Atlas inputs and compare keys, repositories, parent and fix IDs and available issue-field digests with the [9,066-entry peer catalogue and its 3,356-entry casebook](peer-ledger.md). The 313 are disjoint by those identifiers. Neither the catalogue nor the commit subject establishes a true causal method. The log and blob comparisons below cover the Atlas sources available for those checks.

* SUREFIRE-694 shares an exact line with CXF-4002. QPID-8659 repeats a normalized symptom from six earlier reports. Neither belongs to the primary test.
* The remaining 311 include 12 reports with normalized matches in their own project. Keep the 299 without either kind of repeat as a separate sensitivity population before applying difficulty criteria.
* There were no cross-project matches on the modified production file's old blob. These tests do not rule out common code in dependencies or differently named forks.

All 313 distinct parent trees were enumerated. The manifest includes **523,275 regular Java file occurrences** across revisions and zero nonregular Java entries. Qpid contributes 110 revisions and 259,492 file occurrences. Report the primary result without Qpid as a sensitivity check. Source coverage at this point means pinned tree entries. Compilation, variable binding and reachability are separate checks.

## Replay

Use the [previous cache layout](ninth-inputs.md#replay) with W/eleventh. Fetch the pinned repositories and every Jira page ordered by descending key for project = KEY AND issuetype = Bug AND resolution = Fixed. The local pages contain summary, description, created and resolutiondate. Only commitments and aggregate counts are released. Live changes to issue fields must fail their digest check.

```sh
perl atlas/link_inputs.pl "$W" eleventh "$W/eleventh-link.csv" > "$W/eleventh-pairs.csv" &&
cmp results/eleventh-link.csv "$W/eleventh-link.csv" &&
cmp results/eleventh-pairs.csv "$W/eleventh-pairs.csv"
perl atlas/check_inputs.pl "$W" "$W/peer-hard-audit.csv" "$W/casebook-peer.txt" eleventh > "$W/eleventh-overlap.csv" &&
cmp results/eleventh-overlap.csv "$W/eleventh-overlap.csv"
perl atlas/project_census.pl "$W/eleventh" 0.12 eleventh > "$W/eleventh-census.csv" &&
cmp results/eleventh-census.csv "$W/eleventh-census.csv"
```

## Eligibility and graph controls

Apply the [previous difficulty criteria](ninth-project.md) with no retraining. The primary population is clean, remote, strict and outside the prior visible frames. Freeze the eligibility ledger before inspecting any scores. Report the unique subset and the subset outside the broader set of frames separately. Include missing builds as misses. Use the worst tied position, take the best position over changed methods per issue, and require at least ceil(0.8 × primary reports) hits for success. Report the original pool, all-declaration prior, distance and hard-filter controls. Each project graph includes every regular Java file, with both the original and expanded observation sets. The limits on prior roots are only for baseline reproduction.

Run in the cloud with [the pinned lab and JDK prerequisites](ninth-project.md#replay-in-the-cloud).

```sh
export W RUN ATLAS_INTAKE=eleventh PYTHONHASHSEED=0 LOKY_MAX_CPU_COUNT=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
python3 -Bm atlas.ninth "$W" fetch &&
python3 -Bm atlas.ninth "$W" projects &&
python3 -Bm atlas.ninth "$W" prior &&
perl atlas/ninth_gate.pl --eleventh "$W/prospective-eleventh" > "$W/eleventh-intake.csv"
python3 -Bm atlas.ninth_graph "$W" prior &&
python3 -Bm atlas.ninth_graph "$W" all &&
python3 -Bm atlas.ninth_score "$W" prior &&
python3 -Bm atlas.ninth_score "$W" all &&
perl atlas/ninth_gate.pl --eleventh "$W/prospective-eleventh" prior all > "$W/eleventh-gate.csv"
```
