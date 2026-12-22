# New Apache repository candidates

The [scan](results/reserve21.csv) contains all 75 proposed mappings from [Apache project names](https://issues.apache.org/jira/rest/api/2/project) to GitHub. It uses metadata and default references only. No new issue fields, changes, graph scores or labels went into selecting names. This is a convenience sample. Earlier family and branch names informed the choices. Subprojects such as YuniKorn's scheduler interface may cover little of the corresponding issue history. An empty intake is possible.

GitHub provided a default revision for [60 names](results/reserve21.json). Fourteen lookups returned a repository-unavailable error and one repository, ws-woden, advertised no branch heads. For Apache Sentry the lookup also returned a literal branch named HEAD. Only the exact symbolic HEAD line and its corresponding commit pin the project. Every resolved prefix, repository and revision passed the [prior-cohort screen](atlas/later_pins.pl) through intake 20. The [additional checks](atlas/reserve21.t) include the last two intakes' known aliases and the five older-key recoveries. The [peer reconstruction](peer-ledger.md) confirms the 5,165 quality entries are already covered by the hard catalogue screen.

Of these 60, 37 are labelled related before collection. Keep them out of claims about independent projects. The 23 provisionally separate repositories include 12 distinct Apache Commons components. Also report the smaller set excluding all Commons components. Check shared roots, transferred histories, aliases, issue and commit identity, observations and pre-fix blobs before grading. Freeze any new policy before fetching the report fields. A new prefix or a different commit at the tip cannot establish independence.

Run the following after [reconstructing the two peer tables](peer-ledger.md#replay-the-audit). The archived hashes supply the exact reference snapshots even after upstream changes.

```sh
ARCHIVE_INPUTS="$W" prove atlas/reserve21.t
perl atlas/later_pins.pl results/reserve21.json "$W/peer-hard-audit.csv" "$W/casebook-peer.txt" eighteenth nineteenth twentieth
```
