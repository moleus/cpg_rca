# Apache project selections

## After the twenty-first registration

We checked 61 additional candidate names against public Apache Git references. The [screen](results/reserve22.csv) keeps 31 failed repository lookups and 30 [resolved heads](results/reserve22.json). An unavailable lookup applies to the tested repository name. It does not establish that the project has no mirror. Fourteen retained names are provisionally separate, including three Commons components. The remaining 16 belong to known families. The [Jira project responses](results/reserve22-keys.csv) include the previous CASSANDRASC key for CASSSIDECAR. The [test](atlas/reserve22.t) checks identities against earlier panels, peer and archive metadata and recorded aliases.

This is a reserve of repository names only. We have not collected report fields, counted eligible bugs or established independent histories. Prior to an evaluation, freeze the scoring rule, check commits and roots, verify the project and revision for each accepted case, and repeat the content audit. No score is attached to these names.

```sh
ARCHIVE_INPUTS="$W" prove atlas/reserve22.t
```

## After the nineteenth registration

The [next 43 repository heads](results/reserve20.json) have a [branch and family registry](results/reserve20.csv). The search used the same project list and public Git references as the earlier selection. It did not inspect issue text or fixes for the proposed projects. Of 46 proposed names, the selected mirrors for River and Torque were unavailable and ws-woden had no published HEAD. Five repository names were corrected before pinning. Using the same project family convention as before, 31 entries are provisionally separate. The other 12 share a family with another entry or an earlier project. Commons components are treated as separate repositories as in the earlier trials. This definition can miss reused code.

The [check](atlas/reserve20.t) rejects repeated project names, repository names or revisions against the previous screen through intake 19. It also checks the five Causeway links and the old Jira keys found during that intake. A full history comparison, link verification, overlap checks on observations and pre-fix sources, and a frozen scoring policy are still needed before an independent claim. No cases from this list have been scored.

```sh
ARCHIVE_INPUTS="$W" prove atlas/reserve20.t
```

## Before the nineteenth registration

[Revisions](results/next-projects.json) · [Branch names and project families](results/next-projects.csv) · [Check](atlas/later_pins.pl) · [Tests](atlas/later_pins.t)

This is a convenience sample selected from [Apache project metadata](https://issues.apache.org/jira/rest/api/2/project) and canonical GitHub repository names. Selection used the possibility of Java code and historical reports. No report, label or test result was used to choose these pins. The default branch tips are fixed for reproduction. Two of 34 proposed lookups, `apache/river` and `apache/db-torque`, returned no repository. The table records the 32 resolved repositories. Some projects moved, retired or split since their reports were filed. Verify repository membership and history again when linking reports.

The [previous checks](prospective-projects.md) cover the original archives, historical project selections, the [peer tables](peer-ledger.md) and 4,927 linked pairs through intake 17. The new check includes all 17 project selections in intake 18, including those with no qualifying reports, and its 35 linked pairs. All 32 pass the exact key, repository and revision checks against this history. A clean project key alone cannot establish incident independence.

Keep four of the 32 out of the primary group. Apex Malhar shares a family with Apex Core. Batik shares XML Graphics with FOP. Lucene is related to the earlier Lucene/Solr archives. XBean shares Geronimo with another proposal in this list. The other 28 are provisional. Check any shared history, renames, copied observations and matching pre-fix blobs before interpreting transfer. Preserve counts for unsuccessful links and zero-case projects.

Before opening tickets, register the population, model, scoring comparisons and decision criteria. Build every linked parent in full, audit files through candidate coverage, seal the predictions before joining edits and retain all failures. An empty test cannot support a recall estimate.

From the atlas directory, use the [peer projections](peer-ledger.md#replay-the-audit) under W.

```sh
perl atlas/later_pins.pl results/next-projects.json "$W/peer-hard-audit.csv" "$W/casebook-peer.txt" eighteenth
ARCHIVE_INPUTS="$W" prove atlas/later_pins.t
```
