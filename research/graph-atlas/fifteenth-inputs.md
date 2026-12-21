# Prospective collection on 20 Apache projects

[Revision pins](fifteenth.json) · [Jira snapshot fingerprints](results/fifteenth-cohort.csv) · [Loss comparison](whole/ANY-EDIT.md) · [Preceding historical comparison](whole/FOURTEENTH.md)

## Collection checkpoint

We chose 20 Jira projects with distinct Apache repositories outside the previously inventoried project names. This is a convenience sample. Archive status and the number of eligible issues vary. Retain the zero result for Taverna. All 20 default branch tips obtained through GitHub also matched Git references or the commit at the head of the corresponding bare mirror. The 23 Jira pages contain 5,801 fixed bugs before screening. No performance estimate follows from this count.

Keep every report that passes [the existing link rule](atlas/link_inputs.pl), including reports for which the old method retrieval is empty. Check the historical and peer catalogues before calling any report independent. Keep the same full project, clean strict off-stack definition and worst-tie convention as for the fourteenth wave. Require at least one uniquely mapped edit at rank 1 through 10. Include unmapped cases in the denominator of their registered cohort. Freeze the scoring rule using only earlier cohorts before inspecting new target labels. Publish primary eligibility before ranking. Keep separate results for duplicate observations, held-out projects and cases outside frame files. Do not select a winning arm by its score here.

## Intake replay

The cache is disposable. The public fingerprints cover the issue keys and the SHA-256 digest of the four fields in Jira response order, one space and one newline per record. The digest of the empty sequence is recorded for an empty project. New or edited Jira records can invalidate this snapshot. Compare the full table before continuing.

```sh
D="$W/fifteenth"
mkdir -p "$D"
(
  echo prefix,issues,pages,fields_sha256
  perl atlas/intake_pages.pl "$D" $(jq -r 'keys[]' fifteenth.json)
) > "$W/fifteenth-cohort.csv" &&
cmp results/fifteenth-cohort.csv "$W/fifteenth-cohort.csv" &&
perl atlas/pin_trees.pl "$D" fifteenth.json &&
perl atlas/link_inputs.pl "$W" fifteenth "$W/fifteenth-link.csv" > "$W/fifteenth-pairs.csv"
```

The initial public transfers used a shared SSH connection. Two independent requests stopped progressing. The replacement downloader selects HTTPS for the Apache prefix within its own commands and applies a low speed timeout. It requests full commit history and trees with deferred file contents. A repeat run must verify the same commits without moving any existing branch. Check that the listed tree exists, the mirror is complete in history, and the link pass succeeds with lazy fetching disabled. A successful connection alone is insufficient. Use separate complete source mirrors on the cloud worker for graph extraction. No project build or file budget is part of the collection.

## Selection and full tree audit

[Screen](results/fifteenth-link.csv) · [Linked revisions](results/fifteenth-pairs.csv) · [Overlap](results/fifteenth-overlap.csv) · [Per-parent inventories](results/fifteenth-census.csv) · [Observations](results/fifteenth-observations.csv) · [Opaque IDs](results/fifteenth-opaque.csv)

| Criterion | Reports |
| --- | ---: |
| Fixed in Jira | 5,801 |
| Recognized log evidence | 310 |
| One qualifying issue-to-commit link | 183 |
| Fix timestamp at or after report creation | 183 |
| Modified an existing Java production file | 91 |
| Passed the cross-project overlap check | 91 |

Sixteen repositories contributed reports. Hop has the largest intake at 18. The [identity audit](atlas/check_inputs.pl) checked project, issue, parent/fix and available field hashes against 4,728 earlier records and the [9,066-report peer catalogue](peer-ledger.md), including the 3,356 reports in its casebook. The earlier atlas comparison also checked raw and normalized log sequences and pre-change blobs of modified production Java files. There were no cross-project matches under those tests. Within Hop, HOP-4028 and HOP-4224 share normalized log words and a pre-change blob. Preserve both in the intake and show a sensitivity excluding both. These checks cannot rule out every kind of duplicated behavior.

Across all 91 parents, the inventory has 153,787 regular Java file occurrences. Each parent has its own sorted path and blob manifest digest. No Java entry has a nonregular mode. Two symlink occurrences point from a C++ protocol definition path. CELEBORN-2248 has a [Git submodule](https://github.com/apache/celeborn/blob/bc4dc12cae0fee63b5951658f2c89dc5725eec22/.gitmodules) at .github/actions/chart-testing-action. Its [pinned recursive tree](https://api.github.com/repos/helm/chart-testing-action/git/trees/e6669bcd63d7cb57cb4380c33043eebe5d111992?recursive=1) has ten entries, no Java paths, no nested modules and no truncation. An inventory counts each file once per revision. Parsing, symbol binding, traversal and ranking require separate checks.

The 486 recognized log lines include 53 reports with at least two distinct lines. Fourteen reports have a recognized full date and only one has an explicit clock offset. No report repeats a recognized named request identifier on distinct lines. Five reports have an unambiguous UUID on at least one line. Only REEF-348 repeats a UUID and none places it at distinct parsed times with offsets. This provides no basis for rejecting a path on apparent cross-request ordering. Preserve the full graph and use call consistency only within the tested walks.

## Recheck

After the collection steps, use the historical caches and the two peer projections described in [the peer audit](peer-ledger.md). The commands stop on drift.

```sh
cmp results/fifteenth-link.csv "$W/fifteenth-link.csv" &&
cmp results/fifteenth-pairs.csv "$W/fifteenth-pairs.csv" &&
perl atlas/check_inputs.pl "$W" "$W/peer-hard-audit.csv" "$W/casebook-peer.txt" fifteenth > "$W/fifteenth-overlap.csv" &&
cmp results/fifteenth-overlap.csv "$W/fifteenth-overlap.csv" &&
perl atlas/project_census.pl "$W/fifteenth" 0.08 fifteenth > "$W/fifteenth-census.csv" &&
cmp results/fifteenth-census.csv "$W/fifteenth-census.csv" &&
perl atlas/project_observations.pl --fifteenth "$W" 120 > "$W/fifteenth-observations.csv" &&
cmp results/fifteenth-observations.csv "$W/fifteenth-observations.csv" &&
perl atlas/project_observations.pl --fifteenth "$W" 120 --opaque > "$W/fifteenth-opaque.csv" &&
cmp results/fifteenth-opaque.csv "$W/fifteenth-opaque.csv"
```

## Locked comparison

Use only the 79 previously scored primary reports of the fourteenth wave to choose one rule by number of Top 10 hits. Break a tie by the following fixed order. The first two arms reuse the published supplier bonus and prior. The next three use the original graph features with uniform target, any-edit and boundary losses. The next two use body features with any-edit and boundary losses. The last sums reciprocal ranks with offset ten for the supplier bonus, graph any-edit and body boundary arms, using the worst tied rank in each component. Keep all competitors, including tests and methods with a zero prior. Fit the weights for transfer on all 232 preceding primary cases. The earlier 79 are development data for this experiment.

Run the [loss comparison](whole/ANY-EDIT.md) and [body projection](whole/BODY-SIGNAL.md) first. Use the same numerical environment and one BLAS thread for all stages. Publish development.csv and policy.json with the weights before constructing new labels. The latter records the winning rule, the development digest and the digests of both weight files.

```sh
(cd whole && python3 -Bm unittest test_transfer) &&
python3 -B whole/transfer.py calibrate "$BODY_CACHE" whole/results/transfer
```

Generate and freeze eligibility on the 91 new parents using the existing pipeline. This step uses edits solely for cohort membership and accounting. The old audit includes prior ranks. Separate the intake and scoring steps, and do not adjust the policy after viewing any result. Publish the primary membership, then publish predictions.csv before running evaluate. The second checkpoint binds the candidate order and every score including ties and the tail. It contains no target flags.

```sh
ATLAS_INTAKE=fifteenth python3 -Bm atlas.body_project "$W" &&
python3 -B whole/transfer.py seal "$BODY_CACHE" whole/results/transfer
```

```sh
python3 -B whole/transfer.py evaluate "$BODY_CACHE" whole/results/transfer
```

Evaluation replays the locked predictions and requires the same digests. A tie across positions ten and eleven misses. A rank of zero means no mapped target and counts as a miss. Report the registered arm on the entire primary group, the ceiling of four fifths of its size as the required hit count, gains and losses against the prior, and separate project, multiplicity, outside-file and unique results where nonempty. The unique check excludes the HOP-4028 and HOP-4224 pair where eligible. Report the other arms as exploratory. A high result on a small cohort would require replication.

## Checking the score tables

The [independent count check](atlas/transfer_check.pl) reads the published tables using Perl. It checks the development and coefficient digests and repeats selection in the registered tie order. The evaluation check compares the manifests, input counts, candidate order hashes, model-specific cutoff counts, pessimistic ranks and group totals. It uses the target flags of the exported leaders. It cannot verify the names of targets or the scores outside these lists. Full replay of the method archive is still required. The fixture checks that a tie from ten through eleven is a miss and that dropping a competitor or changing a tie rank fails.

```sh
prove atlas/transfer_check.t
perl atlas/transfer_check.pl development
perl atlas/transfer_check.pl evaluation
```

## Smaller replay of the overlap audit

The [historical fingerprint table](results/fifteenth-history.csv) replaces the old Jira pages and Git mirrors **only for this overlap check**. It has 4,728 keys from 130 repositories and 10,137 per-issue source fingerprints. The last three fields are SHA-256 digests of the raw log sequence, its normalized words and each distinct pre-change production blob ID. The replay still needs the old atlas tables, peer projections, new Jira pages and new Git trees. It checks the old identities and historical comparisons again. It trusts the pinned fingerprints, so use the full run to investigate their extraction.

```sh
echo 'e6533fab4a7fac51d867ce26d4472e50b0bdb7c1dec2c5113aafaca9424dd26c  results/fifteenth-history.csv' | shasum -a 256 -c - &&
perl atlas/check_inputs.pl --reuse results/fifteenth-history.csv "$W" "$W/peer-hard-audit.csv" "$W/casebook-peer.txt" fifteenth > "$W/reused-overlap.csv" &&
cmp results/fifteenth-overlap.csv "$W/reused-overlap.csv"
```

To regenerate it during a full run, add `--record "$W/fifteenth-history.csv"` immediately after `atlas/check_inputs.pl` in the verification command above and compare the file with the published one. The full and reduced runs produced identical output for all 91 keys. Removing the last historical record caused the reduced run to stop before comparing the new reports.
