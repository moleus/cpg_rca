# Verified issue revisions on panel 23

[The public pages](whole/EVIDENCE64.md) omit lastEditedAt even for reports where the GitHub GraphQL API supplies the field. This implementation keeps the [original admission test](evidence64.md) and [full population](github59.md). A maintenance check of the API schema used only the presence of the field. No issue from that check enters the sample by virtue of the check.

## Collection and recovery

1. Reproduce the 18 pinned commit histories or reuse the verified mirrors from [the history audit](whole/GITHUB59.md). Split the private links by repository. Require every link count, sorted row hash, repository ID and prior family decision to match. The link table includes the GitHub repository, issue number, parent, change and committer time.
2. Query the official GitHub GraphQL API in serial batches of at most 50 aliases. Identify pull requests, open or incomplete reports and the bug type or label before requesting the text. If the first label page is incomplete, check via REST. Missing records stay unknown. Count explicit null and omitted edit times separately. Each issue summary is counted only once.
3. For possible bugs, request title, body, times and identity. Use the existing log recognizer on the raw body and check creation and closing chronology. Discard out-of-scope topics. Early reasons keep their first failure. In particular a non-bug filtered by metadata receives no classification of its body.
4. For reports still eligible, read the REST issue and every page of events. Require the exact event, normalized time, issue ID, title and full body to agree under [the original function](atlas/GithubEvidence.pm). A report can only reach the candidate column after this check. Input digests, including the REST and event-stream digests at that stage, stay in the private receipts. No title, body or author is stored by this collector. An API timeout never becomes a negative example.
5. The collector saves each observation atomically and restarts from complete records. It pauses between reads and retries selected server errors or failed reads with no response at increasing intervals. Stop on access or rate errors. GitHub may change between calls. A replay of archived receipts establishes internal consistency. Fresh collection may yield different closure state, labels, edit times or event history.

## Reproduction

Use an existing GitHub CLI session with read access to public issue metadata. Run from the Atlas root. Place private outputs outside the repository. D is an empty private directory, M contains the 18 bare mirrors, and the links file is the output of the registered history parser. The authenticated client stays on its original host. Never copy credentials to a worker.

```sh
umask 077
export GIT_NO_LAZY_FETCH=1 GIT_NO_REPLACE_OBJECTS=1
prove atlas/github_evidence64.t atlas/github_version68.t atlas/github_projection69.t
perl atlas/github_links59.pl "$M" > "$D/links.csv" 2> "$D/counts.csv"
awk -F, -v dir="$D" 'NR==1 {h=$0;next} {f=dir "/" $2 ".links"; if(!seen[f]++)print h >f; print >f}' "$D/links.csv"
perl atlas/versions68.pl "$D" > "$D/summary.csv"
perl atlas/versions68.pl "$D" > "$D/repeat.csv"
cmp "$D/summary.csv" "$D/repeat.csv"
perl atlas/handoff68.pl "$D" "$D/summary.csv" public > "$D/digests.csv"
perl atlas/handoff68.pl "$D" "$D/summary.csv" private > "$D/selected.csv"
```

Only publish aggregate counts and digests. The selection, per-issue receipts, bodies and full link rows stay private. Each digest covers lines of issue key, edit time (or explicit null) and a hash of the exact title and body, sorted by issue number in ascending order within a repository. The title and body hash uses canonical UTF-8 JSON for a two-element array.

## Input to the source audit

On the worker, verify all selected lines against the public digests and the pinned links. R holds one REST response per selected synthetic issue key with a .json suffix. M needs full trees for each selected parent and change, without lazy reads. This stage uses only filenames and Git object IDs from the change. It cannot deliver method labels or ranking results.

```sh
perl atlas/project69.pl --verify-only "$D/links.csv" "$D/selected.csv" "$D/digests.csv"
perl atlas/project69.pl "$D/links.csv" "$D/selected.csv" "$D/digests.csv" "$R" "$M" "$D/projection" > "$D/java.csv"
```

[The adapter](atlas/GithubProjection69.pm) checks the fresh title and body against the accepted version and the time against the pinned change. It preserves the exact body for observations. The private page contains only the synthetic key, title, body and creation time. Keep the two Git object sets, exact and tokenized log hashes and the pre-change blob hashes for overlap checks. A modified production file is still only a potential case. Source manifests, family and cross-panel checks, all-source and production graphs, sealed rankings, disclosure and behavioral review are separate stages.

## Results from the pinned histories

[All 6,625 links](results/twentythird-versions68.csv) have receipts. Two ShardingSphere references returned no record in GraphQL. A separate REST read returned HTTP 404 for each. Their status remains unknown. The other responses included 680 pull requests and 5,943 issues. Every returned issue had an explicit edit field, including 4,666 explicit nulls.

| First disposition | Links |
| --- | ---: |
| Missing record | 2 |
| Pull request | 680 |
| Open or incomplete | 12 |
| No matching bug label or type | 4,367 |
| Excluded topic | 111 |
| No recognized log | 1,369 |
| Issue chronology failed | 2 |
| Reopened | 6 |
| Missing closure | 6 |
| Different closing change | 57 |
| Event time failed | 2 |
| Candidate for source checks | 11 |

REST issues and event histories were checked for 82 reports. Nine of the eleven candidates had an explicit null edit time. Two had a dated revision before the change. Seven repositories have a candidate. The [handoff digests](results/twentythird-digests68.csv) cover all 18 repositories, including the eleven with no candidate. These counts precede the production file test, history overlap checks and graph work. They say nothing about Top-10 performance.

Two collection attempts stopped on empty responses. Both preserved the completed records. The third completed after a transient read failure and a bounded retry. Re-reading all private receipts gave a byte-identical aggregate. Regenerating the private selection and public digests from the published counts gave identical files. Run `prove atlas/versions68.t` for the public cross-check.

## Cross-check with older private ledgers

The [overlap comparison](atlas/overlap71.pl) covers the 5,249 cases through panel 21 in the input ledger to panel 22. Its filename refers to the intake it was used to check. The ten later records in panel 22 are outside this ledger. Fields digests exist in 4,646 rows. Exact recognized text and word digests exist for 5,249 rows. There are 11,197 pre-change source entries. Compare each modified production Java blob before and after the change against the historical preimages and both versions within panel 23. Count distinct new reports with a match, excluding a match with itself. No historical postimage coverage is implied. A separate history and inventory comparison is required.

```sh
prove atlas/overlap71.t
perl atlas/overlap71.pl pack "$D/projection/audit.csv" 64 > "$D/private.txt"
perl atlas/overlap71.pl compare "$W/twentysecond-history.csv" 64 < "$D/private.txt"
```

With a limited private transfer channel, replace both widths by 12. Identical full digests must have identical prefixes. Zero prefix matches rules out a full match for that channel. A positive requires full-width verification. The transport envelope has a checksum, one row per selected issue in lexical order and no titles, bodies, filenames or issue keys. Keep it private. The source checks recompute each preimage digest from the object ID. A match flags a possible duplicate for review. Different digests cannot rule out semantic duplicates.
