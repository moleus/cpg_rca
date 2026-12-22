set -eu
set -o pipefail
W=$(cd "$1" && pwd)
D="$W/twentysecond"
R="$W/reader22"
mkdir -p "$D"
export GIT_NO_LAZY_FETCH=1 GIT_NO_REPLACE_OBJECTS=1 GIT_CONFIG_COUNT=3 GIT_CONFIG_KEY_0=gc.auto GIT_CONFIG_VALUE_0=0 GIT_CONFIG_KEY_1=maintenance.auto GIT_CONFIG_VALUE_1=false GIT_CONFIG_KEY_2=pack.threads GIT_CONFIG_VALUE_2=1
shasum -a 256 -c results/twentysecond-lock.sha256
echo "28432d5eb043ea7a15ee9f186326e4a60c6c943fe50beebba7c164c442cdb05e  $W/twentysecond-history.csv" | shasum -a 256 -c -
if ! test -d "$R"; then perl atlas/stage_twentysecond.pl "$R"; fi
perl atlas/pin_trees.pl "$D" twentysecond.json > "$D/check-pins"
perl atlas/later_pins.pl twentysecond.json "$W/peer-hard-audit.csv" "$W/casebook-peer.txt" eighteenth nineteenth twentieth twentyfirst | cmp - "$D/check-pins"
perl atlas/quoted_pages.pl > "$R/quoted_pages.pl"
(echo prefix,issues,pages,fields_sha256; perl -Iatlas "$R/quoted_pages.pl" "$D" $(jq -r 'keys[]' twentysecond.json)) > "$D/check-cohort"
(echo prefix,issues,pages,fields_sha256; perl atlas/intake_pages.pl "$D" $(jq -r 'keys[]' twentysecond.json)) | cmp - "$D/check-cohort"
(echo prefix,id,keys; sh "$R/project_keys.sh" "$D") > "$D/project-keys"
cmp "$D/project-keys" results/twentysecond-keys.csv
perl atlas/link_inputs.pl "$W" twentysecond "$D/check-link" > "$D/check-pairs"
for t in cohort link pairs; do cmp "$D/check-$t" "results/twentysecond-$t.csv"; done
perl -Iatlas "$R/project_census.pl" "$D" 0.06 twentysecond > "$D/check-census"
cmp "$D/check-census" results/twentysecond-census.csv
(unset GIT_NO_LAZY_FETCH; perl -Iatlas "$R/link_metadata.pl" "$D")
perl -Iatlas "$R/linked_trees.pl" "$D" > "$D/check-linked"
cmp "$D/check-linked" results/twentysecond-linked.csv
perl -Iatlas "$R/file_graph.pl" --inventory "$D" > "$D/check-inventory"
perl -Iatlas "$R/check_inputs.pl" --reuse "$W/twentysecond-history.csv" "$W" "$W/peer-hard-audit.csv" "$W/casebook-peer.txt" twentysecond > "$D/check-overlap"
perl -Iatlas "$R/project_observations.pl" --twentysecond "$W" 90 > "$D/check-observations"
perl -Iatlas "$R/project_observations.pl" --twentysecond "$W" 90 --opaque > "$D/check-opaque"
perl -Iatlas "$R/excluded_changes.pl" "$D" twentysecond > "$D/check-exclusions"
perl -Iatlas "$R/renamed_projects.pl" "$D" "$D/legacy-pairs.csv" > "$D/check-renamed"
test "$(wc -l < "$D/legacy-pairs.csv")" -eq 1
perl -Iatlas "$R/intake_boundary.pl" "$D" "$D/check-frames" > "$D/check-boundary"
(cat results/twentyfirst-roots.csv; perl atlas/history_roots.pl "$W" twentysecond | tail -n +2) > "$D/check-roots"
perl -Iatlas "$R/history_membership.pl" "$W" "$W/peer-hard-audit.csv" twentysecond > "$D/check-membership"
for t in inventory overlap observations opaque exclusions renamed boundary frames roots membership; do
    cmp "$D/check-$t" "results/twentysecond-$t.csv"
done
perl -Iatlas "$R/families22.pl" | cmp - results/twentysecond-families.csv
prove atlas/twentysecond_acquisition.t
