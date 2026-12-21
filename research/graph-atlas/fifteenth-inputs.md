# Prospective collection on 20 Apache projects

[Revision pins](fifteenth.json) · [Jira snapshot fingerprints](results/fifteenth-cohort.csv) · [Loss comparison](whole/ANY-EDIT.md) · [Preceding independent test](whole/FOURTEENTH.md)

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
