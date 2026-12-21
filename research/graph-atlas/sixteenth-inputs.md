# Prospective transfer of the recovered error signals

[Results and patch checks](sixteenth-review.md) · [Whole-tree evidence](whole/results/sixteenth/source-content.csv) · [Independent ranks](whole/results/sixteenth/evaluation/ranks.csv)

## Registration before collecting issue pages

The [seven project pins](sixteenth.json) cover FreeMarker, jclouds, Marmotta, Pluto, Shindig, Velocity and XMLBeans. These are a convenience sample of Java projects with distinct repositories in the Apache Jira directory. XMLBeans resolves to the current poi-xmlbeans repository. Check the names, reports, changes, logs and pre-fix source fingerprints against the earlier collections including the fifteenth intake and peer records. Keep collection failures, empty projects and duplicates visible. Shared libraries and communities remain possible across distinct repositories.

Use the [previous link rules](atlas/link_inputs.pl), [full tree requirements](fifteenth-inputs.md) and [eligibility flags](atlas/ninth_gate.pl). Include all clean strict remote reports with no edited method in recognized frames. Retain every Java path and every method in each parent. Retain misses, unresolved calls and unmatched method keys. Count a hit when any uniquely mapped edit has worst-tie rank 1 through 10. The target needs at least four hits per five reports, rounding the required count up. Report the full cohort, duplicates removed and outside-frame-file subset separately. An empty cohort gives no estimate.

**Primary ranking** uses the [frozen fusion](whole/transfer.py) and [recovered error tier](atlas/failure_signals.py) without the optional distance preference. Compute the fusion score with unchanged weights, take the strongest lexical match from the expanded observations, then use `order(base, mat, rows, False)` with that score and match matrix. A zero tier for every method preserves the ordering. No fitting, hard path pruning or access to labels during scoring. Initialization and fusion alone are comparisons. Keep the empty-loop and container diagnostics separate. Do not select among these rules using the new outcomes.

Use the code and weights from [a68b18b](https://github.com/moleus/cpg_rca/tree/a68b18b8ccf5dec26a79fef63d033f0581d5b3c2/research/graph-atlas), with only input and orchestration adaptations. Verify the [locked hashes](results/sixteenth-lock.sha256) before scoring. Publish eligibility before predictions and seal the score digests before comparison with edits. Record if collection or stage audits have exposed prior ranks. Separate acquisition failure from a completed evaluation.

## Collection result

[Pages](results/sixteenth-cohort.csv) · [Link counts](results/sixteenth-link.csv) · [27 parent and fix pairs](results/sixteenth-pairs.csv) · [Source inventories](results/sixteenth-census.csv) · [Overlap](results/sixteenth-overlap.csv) · [Log counts](results/sixteenth-observations.csv) · [Opaque identifiers](results/sixteenth-opaque.csv)

| Screen | Count |
|---|---:|
| Fixed Jira bugs across eight pages and seven projects | 2,515 |
| With recognized log evidence | 85 |
| Exactly one linked non-merge commit | 32 |
| Commit at or after issue creation | 32 |
| Existing Java production file modified | 27 |
| Distinct repositories with linked changes | 6 |
| Distinct pre-fix trees | 27 |
| Regular Java paths summed over trees | 59,796 |

The GitHub repository metadata and seven default branch revisions were pinned in [d4893d5](https://github.com/moleus/cpg_rca/commit/d4893d5327cdf38e2429723cf8ee556af3a5784e) before reading the new Jira pages. The link pass needs a complete page set. A first pass attempted while Marmotta was still downloading failed pagination and its partial results were discarded. Run page verification before linking. Independent transfers of the last four projects agreed on the digests. Both complete passes agreed on all published tables. XMLBeans has no qualifying links. jclouds accounts for 15 of the 27 reports and 49,994 paths. All inventories include tests and examples. They have no nonregular Java entries, links or submodules. The inventory establishes the expected inputs. Verifying source bytes and constructing graphs are separate steps.

The peer comparison covers 9,066 keys and 3,356 casebook memberships, using the repository, issue, revisions and available field digests. The historical comparison extends the [4,728 fingerprints](results/fifteenth-history.csv) with all 91 reports from the last intake. All old records survive byte for byte. Across the new records the check found no prior project or issue matches, parent or fix reuse or report digest collisions. The log strings, normalized log words and 62 per-report pre-fix source fingerprints have no matches in the 4,819-record history or between new reports. These checks cover recorded evidence only. They cannot rule out semantic duplicates.

## Recheck the collection

Start in this directory with a fresh `D` and the [peer projections](peer-ledger.md). Reconstructing the additional 91 fingerprints requires the fifteenth intake's Jira pages and history mirrors. The history output must be a new file. The same check works on a host without any earlier mirrors.

```sh
set -eo pipefail
D="$W/sixteenth"
mkdir -p "$D"
shasum -a 256 -c results/sixteenth-lock.sha256
( echo prefix,issues,pages,fields_sha256
  perl atlas/intake_pages.pl "$D" $(jq -r 'keys[]' sixteenth.json)
) > "$D/check-cohort"
cmp "$D/check-cohort" results/sixteenth-cohort.csv
perl atlas/pin_trees.pl "$D" sixteenth.json
perl atlas/link_inputs.pl "$W" sixteenth "$D/check-link" > "$D/check-pairs"
perl atlas/project_census.pl "$D" 0.08 sixteenth > "$D/check-census"
perl atlas/check_inputs.pl --reuse results/fifteenth-history.csv --extend "$D/history" "$W" "$W/peer-hard-audit.csv" "$W/casebook-peer.txt" fifteenth > "$D/previous"
cmp "$D/previous" results/fifteenth-overlap.csv
perl atlas/check_inputs.pl --reuse "$D/history" "$W" "$W/peer-hard-audit.csv" "$W/casebook-peer.txt" sixteenth > "$D/check-overlap"
perl atlas/project_observations.pl --sixteenth "$W" 120 > "$D/check-observations"
perl atlas/project_observations.pl --sixteenth "$W" 120 --opaque > "$D/check-opaque"
for t in link pairs census overlap observations opaque; do
  cmp "$D/check-$t" "results/sixteenth-$t.csv"
done
```
