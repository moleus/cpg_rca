# Hypothesis B · pre-analysis plan · 2026-12-31 UTC

Frozen before downloading study issues, generating rankings or measuring outcomes.
One wiring check on Lang-1 (LANG-747) tested JIRA history, a codeload archive
and reverse patch direction. Exclude that issue everywhere. This is a new
benchmark cohort. The earlier 561 misses are neither inputs nor denominators.

## Inputs and split

* Use the active-bugs tables of Defects4J at 8c16da8230843cdc918eaf4ddb449637f02b83c6.
  Choose Commons Lang, Math, Compress, Collections and Codec for public JIRA
  support and separate codebases. Keep smallest numeric bug ID per issue,
  then take up to 32 unique issues per project, sorted by ascending SHA-256
  of UTF-8 "rcab1|<report.id>". No replenishment. No development set,
  no model fitting, graph, parameter sweep or feedback from test outcomes.
* Original JIRA summary and description only. Rewind summary and description
  edits in reverse using a complete changelog. Reject incomplete/inconsistent
  history, empty query, patch-like unified diffs, explicit fix proposals and
  commit links. Never query using comments, resolution, filenames from
  patches, tests, labels, fixed revisions or future field values. Record UTC
  issue creation and buggy snapshot times. A report can postdate the buggy
  snapshot. The buggy snapshot, not an issue-date checkout, is the target.
* Index all parseable concrete Java method and constructor declarations in
  the buggy revision's production src/main/java or legacy src/java trees.
  Skip tests/examples outside them and files with parse errors. Require
  at least 50 methods. No path narrowing using ground truth. Cache hashes,
  failures and exclusions. Do not retry denied or rate-limited data.
* Complete ranking before opening benchmark source patches for scoring.
  Evaluate only uniquely located buggy-side hunk context (whole hunk at the
  declared coordinate or unique exact match elsewhere, line endings normalized).
  Require every patch hunk to match, every changed production line to map
  to a concrete method, and at least one method. Use innermost declaration.
  Pure insertions need both adjacent lines in the same method. Ignore whitespace
  and comment-only edits when assigning changed lines. Score any touched method
  as relevant, retain multiple targets. Annotate labels as proxies.

## Retrieval

* Same ordered universe and deterministic tie-break by relative path, start
  and end position for all arms, exactly 50 unique returned methods per issue.
  BM25 with positive log IDF, k1=1.2, b=.75 and unique query terms. Index
  full lowercased identifiers plus camel-case, digit and underscore subtokens,
  path/package, class, Java basename, signature, body and immediately preceding
  Javadoc. Repeat class and method names once. Keep raw tokens for exact
  symbol matching. Do not exclude methods with zero BM25.
* CF expands on case-sensitive class names and Java filenames in the query.
  Qualified names and paths restrict to the matching package/path when
  supplied. Bare homonyms remain ambiguous. Prefer qualified matches, then
  rank by the same BM25, ties as above. Anchor signal has higher priority
  for Java stack frames with method/line, qualified method references,
  source file:line or exact diagnostic strings (at least 12 chars, 3 words).
  Do not relax a failed qualified reference to a bare class.
* Reserve positions 3, 6, ..., 45 for expansion, with ordinary BM25 backfill
  and same ordering elsewhere. Skip duplicates. Per-class cap of 3 affects
  only the promoted slots, grouped by source path and declaring class.
  Frozen arms: BM25, CF without cap, CF with cap, CF+anchors without cap,
  CF+anchors with cap (primary). No separate final reranker.

## Outcomes and controls

Primary is paired any-target recall@50 for CF+anchors with cap vs BM25,
then Top10. Report Top1/5/10/50, target-level recall, gross wins/losses,
false candidates (unlabeled results) and newly admitted false candidates,
baseline miss recoveries, coverage, overhead, errors, per-project slices.
Equal issue weights. 95% paired percentile bootstrap, 10,000 draws,
seed 20261231, resample project clusters with replacement. Few clusters,
exploratory uncertainty. Report leave-one-project-out variation. Track
wall time, ranking latency per arm with shared text score, peak process RSS.
Only recommend follow-up on gains with no point decline in Top10. No
production decision from this study. No adaptation after metrics.
Test generated positive/negative controls, including cross-package
homonyms, misleading stack location and absent anchors, separately.
