set -eu
set -o pipefail
W=$(cd "$1" && pwd)
D="$W/twentyfirst"
R="$W/reader21b"
mkdir -p "$D"
export GIT_NO_LAZY_FETCH=1 GIT_NO_REPLACE_OBJECTS=1
shasum -a 256 -c results/twentyfirst-lock.sha256
echo "aafb8936c618b802064ba090474f00898edf7c01a3675ae250efb71f3a20c38f  $W/twentyfirst-history.csv" | shasum -a 256 -c -
if ! test -d "$R"; then perl atlas/reader21_cases.pl "$R"; fi
perl atlas/pin_trees.pl "$D" twentyfirst.json > "$D/check-pins"
perl atlas/later_pins.pl twentyfirst.json "$W/peer-hard-audit.csv" "$W/casebook-peer.txt" eighteenth nineteenth twentieth | cmp - "$D/check-pins"
(echo prefix,issues,pages,fields_sha256; perl atlas/intake_pages.pl "$D" $(jq -r 'keys[]' twentyfirst.json)) > "$D/check-cohort"
(echo prefix,id,keys; sh "$R/project_keys.sh" "$D") > "$D/project-keys"
cmp "$D/project-keys" results/twentyfirst-keys.csv
perl atlas/link_inputs.pl "$W" twentyfirst "$D/check-link" > "$D/check-pairs"
for t in cohort link pairs; do cmp "$D/check-$t" "results/twentyfirst-$t.csv"; done
perl -Iatlas "$R/project_census.pl" "$D" 0.06 twentyfirst > "$D/check-census"
cmp "$D/check-census" results/twentyfirst-census.csv
(unset GIT_NO_LAZY_FETCH; perl -Iatlas "$R/link_metadata.pl" "$D")
bash atlas/nested21.sh "$D"
perl -Iatlas "$R/linked_trees.pl" "$D" > "$D/check-linked"
cmp "$D/check-linked" results/twentyfirst-linked.csv
perl atlas/modules21.pl "$D" | cmp - results/twentyfirst-modules.csv
perl -Iatlas "$R/file_graph.pl" --inventory "$D" > "$D/check-inventory"
perl -Iatlas "$R/check_inputs.pl" --reuse "$W/twentyfirst-history.csv" "$W" "$W/peer-hard-audit.csv" "$W/casebook-peer.txt" twentyfirst > "$D/check-overlap"
perl -Iatlas "$R/project_observations.pl" --twentyfirst "$W" 90 > "$D/check-observations"
perl -Iatlas "$R/project_observations.pl" --twentyfirst "$W" 90 --opaque > "$D/check-opaque"
perl -Iatlas "$R/excluded_changes.pl" "$D" twentyfirst > "$D/check-exclusions"
perl -Iatlas "$R/renamed_projects.pl" "$D" "$D/legacy-pairs.csv" > "$D/check-renamed"
test "$(wc -l < "$D/legacy-pairs.csv")" -eq 1
perl -Iatlas "$R/intake_boundary.pl" "$D" "$D/check-frames" > "$D/check-boundary"
(cat results/twentieth-roots.csv; perl atlas/history_roots.pl "$W" twentyfirst | tail -n +2) > "$D/check-roots"
perl -Iatlas "$R/history_membership.pl" "$W" "$W/peer-hard-audit.csv" twentyfirst > "$D/check-membership"
for t in inventory overlap observations opaque exclusions renamed boundary frames roots membership; do
    cmp "$D/check-$t" "results/twentyfirst-$t.csv"
done
perl atlas/families21.pl | cmp - results/twentyfirst-families.csv
prove atlas/twentyfirst_acquisition.t
