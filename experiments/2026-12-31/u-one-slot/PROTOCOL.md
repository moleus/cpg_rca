# U · Analysis plan before reading any study patch

**Question.** Does one direct call neighbor add more issue hits than it
displaces at 50? Compare Joern with our independent source graph, a
repository-style full-name projection and exact text anchors. No tuning.
No case selection by predicted answer, graph coverage or rank of a target.

## Retrospective sample

Convenience frame of eight distinct public Java projects outside A/B/J/N.
We inspected archive counts, source layouts, license files and aggregate
closing-keyword frequency before specifying the frame. Use all GH Archive
IssuesEvent openings from 2015 through 2024 inclusive at these exact names,
via ClickHouse Play, and the pinned Git histories. Require a unique non-merge
commit containing a local Fix(es/ed), Close(s/d) or Resolve(s/d) reference
to one issue. This is a closure proxy. Keep the fix-keyword subset separate
as a sensitivity check. Exclude ambiguous multi-issue links, sensitive and
patch/proposal text and openings with ambiguous timestamps. Do not fetch
current issue state, comments, CI inputs or third-party tests.
Require both fix clocks after the opening by >3 hours. Use the latest
first-parent revision with all ancestor author and committer clocks
>3 hours before the opening, ancestral to the fix parent. Use both opening
timestamps conservatively. Cap at 30 cases per project in ascending SHA-256
order of repository and issue number. No replenishment. The sample is
conditioned on later closure metadata. Never pass that metadata to ranking.

## Locked ranking rules

Index concrete Java methods and constructors from main production roots
(Kryo src/com, otherwise Maven main java, excluding benchmarks and examples)
using tree-sitter. Minimum 50. BM25 k1=1.2, b=0.75, positive Robertson
IDF, unique query terms. Index path, enclosing type, method signature and
body including comments with whole identifiers and split terms. Ties by
source position after path. Query only opening title and body.

Keep the first 49 BM25 methods in order. Alternatives for slot 50 are

* BM25 rank 50 as reference.
* Exact class or file and, separately, strongest exact class/member,
  explicit method or class anchor, with BM25 order breaking ties.
* One outgoing step from the first five positive BM25 methods. Prefer
  most distinct supporting seeds, then earliest seed, then BM25.
  Apply identically to raw internal Joern CALL edges, full-name field
  lookup, and an independent Java AST graph resolving invocation by
  name and arity with same-type or explicit owner preference and unique
  global fallback. No Joern input to the AST graph.

Fall back to BM25 rank 50 without a candidate. Also report full-budget
exact-first ranking as a separate comparator. All arms have 50 unique
methods. No rank fitting or retries based on outcomes. Freeze all lists
and hashes before inspecting changed files or diff text.

## Labels after sealing

Require at least one changed Java production file. Every changed in-scope
file must be a modification and byte-identical between the indexed snapshot
and fix parent. Require each hunk to map unambiguously to one concrete
old method via changed lines, using strictly internal gaps for pure
insertions. Reject out-of-scope hunks within these files, parse failures
and cross-method ambiguity. Deduplicate targets within report. Report the
subset without insertion-only hunks. These proxies include incidental
changes and may include features. They do not prove root cause.

Count any-hit Recall@50, paired gains and losses against BM25, target
recovery and displacement including changes within already successful
cases, swaps, fallbacks and unlabelled admissions. Report per-project paired
95% intervals and paired resampling by project for pooled hit differences.
Include an opportunity ceiling from uncapped one-hop neighbors. Show
attrition, including projects with no eligible labels. Unit tests use only
original synthetic controls and never enter real counts. Static analysis
only. No third-party source, events, diffs or per-issue records in outputs.
