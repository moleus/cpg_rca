# Do any of the new projects share Git history?

The [registration](https://github.com/moleus/cpg_rca/commit/9db044665ba143cfe3a648ea761e949f9cf55c24) places 28 project keys in the primary group and four in related families. The history checks support two of these exclusions. Keep all four as registered.

* APEXCORE and APEXMALHAR have the same root commit, `3266a79d40ce03c83643f7f0bd4ed3df1be7389a`. No published parent or fix from the earlier pair ledger was found in the pinned Malhar history. Comparing the pair IDs alone misses the relationship.
* LUCENE contains both revisions for 28 reports recorded under the repository name solr in the supplied archives. All 56 matching revisions are accounted for. There is no partial pair. A repository-name check by itself misses this case.
* The other two family exclusions are BATIK and XBEAN. A family relationship need not preserve shared Git commits.

## What was compared

The [root table](results/nineteenth-roots.csv) covers every project pin in 17 previous manifests, including project aliases, plus the 32 new pins. It includes 340 earlier root occurrences from 194 repositories and 47 new occurrences. Only the Apex root intersects those earlier histories. None is common to two of the new pins. In a finite unmodified Git history two tips sharing a commit also share a root, even if the histories were subsequently merged into unrelated projects. Squashes and rewritten imports can remove this evidence.

The [revision table](results/nineteenth-membership.csv) scans all 249,935 commit occurrences reachable from the new pins against both ends of all 4,962 previous links, the 9,066 [peer pairs](peer-ledger.md) and 1,572 [archived pairs](archive-overlap.md). There are no earlier or peer revision matches. Only Lucene intersects the archived revisions. This second check covers collections for which the project-wide root test had no pinned history. It cannot rule out other shared commits in such repositories.

The reader checks bare non-shallow histories for the roots, rejects graft files, disables object replacement and suppresses lazy downloads. Both comparisons use commit IDs only. They complement the checks of project families, raw and normalized log identities, and changed pre-fix blobs. No issue summaries or source contents enter the history comparison.

## Replay

From the atlas directory, use the historical bare mirrors under W as in the [intake protocol](nineteenth-inputs.md) and the [peer projection](peer-ledger.md#replay-the-audit).

```sh
set -eo pipefail
perl atlas/history_roots.pl "$W" next reserve fourth fifth sixth seventh eighth ninth tenth eleventh twelfth thirteenth fourteenth fifteenth sixteenth seventeenth eighteenth nineteenth | cmp - results/nineteenth-roots.csv
perl atlas/history_membership.pl "$W" "$W/peer-hard-audit.csv" | cmp - results/nineteenth-membership.csv
prove atlas/history_membership.t
```
