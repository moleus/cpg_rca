set -eu
set -o pipefail
W=$(cd "$1" && pwd)
D="$W/twentieth"
R="$W/reader20"
mkdir -p "$D"
export GIT_NO_LAZY_FETCH=1 GIT_NO_REPLACE_OBJECTS=1
shasum -a 256 -c results/twentieth-lock.sha256
echo "971ffb97238ec3ff3bb2ca8dbb8aac8fd3e5807bdd0deaa94fc3e56b25afd654  $W/twentieth-history.csv" | shasum -a 256 -c -
if ! test -d "$R"; then perl atlas/stage_twentieth.pl "$R"; fi
perl atlas/pin_trees.pl "$D" twentieth.json > "$D/check-pins"
perl atlas/later_pins.pl twentieth.json "$W/peer-hard-audit.csv" "$W/casebook-peer.txt" eighteenth nineteenth | cmp - "$D/check-pins"
(echo prefix,issues,pages,fields_sha256; perl atlas/intake_pages.pl "$D" $(jq -r 'keys[]' twentieth.json)) > "$D/check-cohort"
(echo prefix,id,keys; sh "$R/project_keys.sh" "$D") > "$D/project-keys"
cmp "$D/project-keys" results/twentieth-keys.csv
perl atlas/link_inputs.pl "$W" twentieth "$D/check-link" > "$D/check-pairs"
for t in cohort link pairs; do cmp "$D/check-$t" "results/twentieth-$t.csv"; done
perl -Iatlas "$R/project_census.pl" "$D" 0.06 twentieth > "$D/check-census"
cmp "$D/check-census" results/twentieth-census.csv
(unset GIT_NO_LAZY_FETCH; perl -Iatlas "$R/link_metadata.pl" "$D")
perl -Iatlas "$R/linked_trees.pl" "$D" > "$D/check-linked"
cmp "$D/check-linked" results/twentieth-linked.csv
perl atlas/file_graph.pl --inventory "$D" > "$D/check-inventory"
perl -Iatlas "$R/check_inputs.pl" --reuse "$W/twentieth-history.csv" "$W" "$W/peer-hard-audit.csv" "$W/casebook-peer.txt" twentieth > "$D/check-overlap"
perl -Iatlas "$R/project_observations.pl" --twentieth "$W" 90 > "$D/check-observations"
perl -Iatlas "$R/project_observations.pl" --twentieth "$W" 90 --opaque > "$D/check-opaque"
perl -Iatlas "$R/excluded_changes.pl" "$D" twentieth > "$D/check-exclusions"
perl -Iatlas "$R/renamed_projects.pl" "$D" "$D/legacy-pairs.csv" > "$D/check-renamed"
test "$(wc -l < "$D/legacy-pairs.csv")" -eq 1
perl atlas/intake_boundary.pl "$D" "$D/check-frames" > "$D/check-boundary"
(cat results/nineteenth-roots.csv; perl atlas/history_roots.pl "$W" twentieth | tail -n +2) > "$D/check-roots"
perl atlas/history_membership.pl "$W" "$W/peer-hard-audit.csv" twentieth > "$D/check-membership"
for t in inventory overlap observations opaque exclusions renamed boundary frames roots membership; do
    cmp "$D/check-$t" "results/twentieth-$t.csv"
done
perl atlas/families20.pl | cmp - results/twentieth-families.csv
prove atlas/twentieth_acquisition.t
