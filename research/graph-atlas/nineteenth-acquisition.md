# Which reports can enter the nineteenth graph trial?

The [registration](nineteenth-inputs.md) fixes the evaluation rules. This checkpoint lists what can be reconstructed before the graph is built. No issue had to fit a file count, a particular stack depth or a graph budget.

| Population | Projects | Fixed bugs | Reports with logs | One fix link | Chronological | Production pairs | Repositories with pairs | Regular Java paths |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Separate families | 28 | 17,828 | 550 | 182 | 179 | 45 | 12 | 43,410 |
| Related families | 4 | 3,920 | 55 | 30 | 30 | 20 | 3 | 75,791 |
| Registered | 32 | 21,748 | 605 | 212 | 209 | 65 | 15 | 119,201 |

The [page fingerprints](results/nineteenth-cohort.csv) cover 65 pages. The [link counts](results/nineteenth-link.csv) include projects without a match. The [exclusion audit](results/nineteenth-exclusions.csv) found 362 reports without a qualifying reference, 31 with multiple matches and three whose fix predates the report. Of the 209 chronological links, 132 touch no Java, 11 touch Java only outside the production definition and one APEXMALHAR fix adds its only affected production file. That file has no pre-fix method to rank. The [65 pairs](results/nineteenth-pairs.csv) each modify an existing production file. Attribution of an edit to a method and the test for an off-stack cause come later.

## Independence and observations

The [history audit](nineteenth-history.md) confirms shared history between projects with different names. The [overlap table](results/nineteenth-overlap.csv) identifies one previous match. XBEAN-190 has the same raw and normalized log as MYFACES-2149. Keep it in the build and exclude it from independent scoring. ARROW-401 and ARROW-402 share a normalized log. Report sensitivity to dropping both. The [observations](results/nineteenth-observations.csv) contain 251 log lines, with just one line in 32 reports. None has a [usable repeated opaque identifier](results/nineteenth-opaque.csv) for inferring event order. A Jira excerpt cannot establish the fraction of events omitted by its author.

## Source coverage

The [manifests](results/nineteenth-census.csv) count regular paths for each parent, including repetitions across versions. Every one of the [46 symbolic links and eight submodule entries](results/nineteenth-linked.csv) has an explicit disposition. All seven Java links resolve to the regular file `core/sql/src/main/java/org/trafodion/sql/TrafConfiguration.java` within their own tree. Count each target once per tree. Four nonportable Windows message-file links remain unresolved. The [eight pinned nested trees](results/nineteenth-nested.json) contain 803 entries and zero Java sources. Compare the manifests with the actual blob and parsing receipts before claiming coverage.

## Changes of project key

[Project metadata](results/nineteenth-keys.csv) exposed two prior keys, ISIS for CAUSEWAY and ZEST for POLYGENE. Of [17 reports with logs](results/nineteenth-renamed.csv), 13 have a historical reference whose old key resolves to the same Jira issue ID. Counting distinct fixes across both names recovers [five unique chronological pairs](results/nineteenth-legacy-pairs.csv) in Causeway. They contribute [21,168 regular Java paths](results/nineteenth-legacy-census.csv) and [36 lines](results/nineteenth-legacy-observations.csv). The [joint overlap check](results/nineteenth-legacy-overlap.csv) found no matches. Keep this recovery as a separate diagnostic since the registered linker only used current keys. Replaying all 70 together reproduced the original 65 rows byte for byte in all five tables. Future registrations should freeze verified historical project keys before scanning commit subjects.

## Replay

Run the [preflight](nineteenth-inputs.md#preflight) from the atlas directory. Use a fresh cache or the retained page snapshots. Jira can change, so stop on any fingerprint mismatch. The tree fetches below are partial Git mirrors. The metadata reader obtains the link text and submodule maps for the 65 parents. The final mirror comparison runs with automatic Git downloads disabled.

```sh
set -eo pipefail
D="$W/nineteenth"
R="$W/reader19"
perl atlas/pin_trees.pl "$D" nineteenth.json > "$D/pins.log"
perl atlas/later_pins.pl nineteenth.json "$W/peer-hard-audit.csv" "$W/casebook-peer.txt" eighteenth | cmp - "$D/pins.log"
(echo prefix,issues,pages,fields_sha256; perl atlas/intake_pages.pl "$D" $(jq -r 'keys[]' nineteenth.json)) > "$D/check-cohort"
(echo prefix,id,keys; sh atlas/project_keys.sh "$D") > "$D/project-keys"
cmp "$D/project-keys" results/nineteenth-keys.csv
perl atlas/link_metadata.pl "$D"
perl atlas/pin_trees.pl "$D/nested" results/nineteenth-nested.json
export GIT_NO_LAZY_FETCH=1 GIT_NO_REPLACE_OBJECTS=1
perl atlas/link_inputs.pl "$W" nineteenth "$D/check-link" > "$D/check-pairs"
perl -Iatlas "$R/project_census.pl" "$D" 0.06 nineteenth > "$D/check-census"
perl -Iatlas "$R/check_inputs.pl" --reuse "$W/nineteenth-history.csv" "$W" "$W/peer-hard-audit.csv" "$W/casebook-peer.txt" nineteenth > "$D/check-overlap"
perl -Iatlas "$R/project_observations.pl" --nineteenth "$W" 90 > "$D/check-observations"
perl -Iatlas "$R/project_observations.pl" --nineteenth "$W" 90 --opaque > "$D/check-opaque"
perl atlas/excluded_changes.pl "$D" nineteenth > "$D/check-exclusions"
perl atlas/renamed_projects.pl "$D" > "$D/check-renamed"
perl atlas/linked_trees.pl "$D" > "$D/check-linked"
for t in cohort link pairs census overlap observations opaque exclusions renamed linked; do
    cmp "$D/check-$t" "results/nineteenth-$t.csv"
done
sh atlas/legacy_keys.sh "$W" "$D/supplement"
for t in pairs census overlap observations opaque; do
    cmp "$D/supplement/additional-$t.csv" "results/nineteenth-legacy-$t.csv"
done
prove atlas/nineteenth_acquisition.t
```

Use a new supplement directory for each run. Run the [two history checks](nineteenth-history.md#replay) separately with the earlier mirrors available.
