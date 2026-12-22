# New projects with GitHub issue histories

This is a prospective protocol. No counts of issue-level successes are implied by the plan. The [18 repository identities](results/github59.csv) and [18 pins](twentythird.json) come from Apache repository metadata and the Git references for the listed default branches. The archived InLong repository stays in scope. Seata resolves to incubator-seata. A different tracking system may have different coverage and reporting conventions. Keep this panel separate from the Jira panels.

## Eligibility before reading issues

1. Walk every reachable commit at each pin. Require full history with no grafts or replacements. Record all root commits, counts and [comparison with prior data](peer-ledger.md). Reject known repository names, aliases, roots shared with prior projects or other new projects, and any history intersecting the 5,259 earlier pairs, the peer's 9,066 reports or the archive revisions. Family review must additionally reject renamed repositories and related projects, even if the commits differ. Report all exclusions. A disjoint history alone cannot prove independence.
2. On commits with exactly one parent, parse local numbered references with an explicit close, resolve or fix verb in the subject or body. Ignore plain mentions, fenced or inline code and quoted lines handled by the [parser](atlas/GithubLinks.pm). Reject references detected with another closing target, conflicting owners, reverts, backports, cherry picks and flagged security topics. Reject IDs with multiple recognized single-parent links including excluded commits. Merge-only and indirect links are outside this population. The parser is a reproducible heuristic, not evidence that an issue was actually closed by a commit.
3. Store per-project digests of the candidate link rows ordered by issue number. Keep those rows and raw issue bodies private during acquisition. Check complete enumeration and the candidate digests on a repeat before advancing. Record network or access failures separately from empty results.

## Reproduce the metadata stage

From this directory use new scratch directories W and U and the [pinned peer export](peer-ledger.md). The reader generator only builds tools. This stage uses no issue bodies or held-out labels.

```sh
export GIT_CONFIG_COUNT=2 GIT_CONFIG_KEY_0=gc.auto GIT_CONFIG_VALUE_0=0
export GIT_CONFIG_KEY_1=maintenance.auto GIT_CONFIG_VALUE_1=false
export GIT_NO_LAZY_FETCH=1 GIT_NO_REPLACE_OBJECTS=1
perl atlas/stage_twentysecond.pl "$U/reader"
perl atlas/metadata59.pl pins > "$U/pins.pl"
perl atlas/metadata59.pl membership "$U/reader" > "$U/membership.pl"
perl -Iatlas "$U/pins.pl" "$W/twentythird" twentythird.json
perl atlas/history_roots.pl "$W" twentythird > "$U/roots.csv"
perl -Iatlas "$U/membership.pl" "$W" "$W/peer-hard-audit.csv" twentythird > "$U/members.csv"
perl atlas/github_links59.pl "$W/twentythird" > "$U/links.csv" 2> "$U/counts.csv"
perl atlas/github_screen59.pl "$U/roots.csv" "$U/members.csv" "$U/counts.csv" "$U/links.csv"
prove atlas/github_links59.t atlas/github_screen59.t
```

The history filter tree:0 defers downloading file contents until source acquisition. Every selected parent still requires its complete recursive tree, every Java file in the all-source projection and a separate production projection. There is no project-size or file-count cutoff.

## Functional bug panel

Require a closed, completed issue in the same repository with an explicit bug type or a bug label, excluding pull requests and security issues. Verify the associated closing commit and chronology from parsed timestamps. Use only a title and body established to predate the change. Exclude unknown chronology from the primary evaluation. Ignore comments, later edits, attachments, author identity and the fix during prediction. Apply the existing log recognizer and production Java modification test. Reject overlap by issue, parent or fix, text digest, changed blobs and source manifest, including cross-panel aliases. Keep a reason and a count for each rejection. Report all stages with unmapped, unbuildable and no-anchor cases visible. Handle unavailable evidence as missing.

Use the [frozen scoring rules](twentysecond-inputs.md) with common versus distant as the primary comparison. A blind run uses observations and pre-fix graphs alone. Publish the seven complete order receipts and verify an identical second pass before opening method labels. Count worst ranks across ties and a report hit for any directly edited pre-existing method in the first ten. Report the full cohort, then the separate-project subset with no edited stack or log method and minimum mixed call distance at least three or absent. Keep incompletely mapped cases in the coverage ledger. Do not select by rank, count extra solutions for a single report or transfer test cases into training. Give project counts, changes in both directions and a post-disclosure behavioral sensitivity analysis. The target needs at least ceil(0.8 × N) hits on a nonempty independent hard panel. Report a small panel as limited evidence.
