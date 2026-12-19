# From the parent tree to the ranked method

The [independent census](results/project-census.csv) covers 341 distinct direct parents in 41 Apache repositories. The original slice and ancestry manifests selected 5,731 of 765,547 tracked Java files across those parents. Repeated files count once per checkout. None of the 341 selections covered the entire Java tree. The earlier retrieval stage could still score methods outside these files. The loss applies to the compiler evidence available for reranking.

## What the check proves

[The census](atlas/project_census.pl) resolves each fix's first parent in a separate bare Git mirror, verifies it against the published pair, then lists that parent's tree with NUL termination. It matches every selected name and all 442 available eighth-wave object IDs. For older selections only the names were archived. The independent digest is SHA-256 over records in path byte order, each formed from the 40-byte ASCII object ID, two spaces, path and LF. There were no nonregular Java entries. Gitlinks are recorded separately. Nested repositories, build-generated sources absent from Git, external binaries and other programming languages are outside this source universe.

[The stage table](results/project-gate.csv) always retains all 341 cases. A zero in verified means the matched three-build evidence is absent from this release. Blank cells are unknown. This flag marks a successful reconciliation of the published records, including the complete input manifest. It says nothing about semantic completeness. Counts for declarations, reads and writes, call sites, roots and methods are separate. Columns ending in path count **target methods** reached, not distinct paths. Pool and soft scores refer to the unchanged historical ranking set. A zero rank means no target survived in that set. Hard is a diagnostic that discards candidates without a receiver path.

The [join](atlas/project_gate.awk) checks parent and tree IDs, the full manifest and the actual compiler input, scope sizes, sum of edge types, the partition of syntactic calls, the baseline and target counts. It rejects a substituted manifest and a changed baseline. An earlier capture with the same number of files is insufficient.

## Complete historical replay

All 341 rows now have three reconciled builds. The [313 earlier reports](whole/HISTORICAL.md) and [28 eighth reports](whole/EIGHTH.md) are disjoint. The numbers below are development replays with a common initializer. The [original first evaluations](results/through-eight-summary.csv) used different frozen models.

| Stage | Methods | Reports with at least one match |
|---|---:|---:|
| Changed methods in pre-fix source | 1,255 | 341 |
| Mapped in the original file selection | 289 | 120 |
| Mapped with the production predicate | 1,255 | 341 |
| Mapped with every tracked Java file | 1,255 | 341 |
| At least one expression in that method | 1,249 | 341 |
| Values path from a target to the observations | 214 | 139 |
| Receiver path from a target to the observations | 361 | 165 |
| Target in the historical ranking pool | 694 | 307 |
| Target both in that pool and on a receiver path | 298 | 153 |
| [Receiver witness touches an edited old line](project-hunks.md) | 70 | 44 |

These are intersecting checks. The expression, path and pool tests each start from the mapped targets. The last row covers every target regardless of pool. Only 252 reports have every target in the old pool. Five of 538,688 old candidates lack a unique mapping. All 710 logger and 1,621 frame roots supplied to these builds mapped. The [upstream audit](project-roots.md) found additional observations before that selection.

Across 765,547 parsed entries, 6,648,794 of 6,715,953 explicit method records have compiler bindings. There are 8,389,500 locals, 7,124,846 parameters, 1,613,852 instance fields and 1,103,960 static fields. At 52,209,173 accesses the visitor finds a source declaration. At 1,665,538 it does not. Of 39,983,063 syntactic calls and creations, 18,464,037 bind to project methods, 12,173,313 resolve elsewhere, 9,291,438 remain uncertain and 54,275 go unvisited. There are 6,808 syntax and 12,126,802 attribution diagnostics with incomplete classpaths. The file census alone cannot certify complete data flow.

The initialized prior finds 100 cases in the first ten. The fixed receiver increment gives 97. Requiring a receiver path gives 61, gaining 12 and losing 51 against the prior. [Promotion limits](project-limits.md) explain why bigger graphs alone do not suffice. The original slice and ancestry budgets have been removed from the all-Java compiler input. The original pool survives here as a paired control.

## Matched comparison across seven projects

The [28 complete builds](whole/EIGHTH.md) match all 38,444 Java entries from the independent census. All 59 logger and 99 frame seeds used by the control match source declarations. [Additional frame observations](project-roots.md) are measured separately. The change from 442 selected files to all tracked Java maps 228 of 228 target methods, up from 14 in nine reports. Only 227 have an expression in the graph. The original scoring pool contains 76 of the 228, covering 26 reports. Values reach eleven target methods in eight reports. Receivers reach 15 in nine reports, including 14 targets in the pool. Across all reports, five of eight prior hits have no path to a target in the pool. Even a perfect promotion limited to reached targets while preserving all eight hits could cover at most 14 of 28. This limit applies to this search and promotion policy.

The 492,233 explicit methods include 491,087 bound methods. There are 406,264 local, 492,865 parameter, 92,609 instance and 90,867 static declarations. The graph links 3,257,224 read/write nodes to declarations and leaves 95,753 without a source declaration. Among 2,161,870 syntax call sites, the visitor missed 1,354. The compiler produced 27 syntax and 804,802 attribution diagnostics. JVM [controlled changes](whole/results/probes.csv) expose both missed real dependencies and spurious transfer between objects or calls.

## First paired checkpoint, Sqoop

All 8,483 Java inputs in the 15 [Sqoop builds](whole/results/sqoop-build.csv) match the independent manifest. The compiler saw 66,801 explicit methods, 88,186 local declarations, 75,393 parameters, 10,922 instance fields and 17,534 static fields. At 500,452 read or write nodes the graph has a declaration in source. Another 21,247 lack that link. In the [signature control](whole/DEPENDENCIES.md) these counts are 500,458 and 24,399. An external variable can resolve to an element with no project declaration. This counter measures source binding and does not count every expression the visitor may have skipped.

| Stage | Selected sources | Production | All Java |
|---|---:|---:|---:|
| Reports with at least one target mapped | 5 | 15 | 15 |
| Mapped target methods out of 24 | 7 | 24 | 24 |
| Reports with a receiver path | 1 | 5 | 5 |
| Receiver targets out of 24 | 1 | 9 | 9 |
| Top-10 with the fixed distance bonus | 4 | 4 | 4 |
| Top-10 after requiring a path | 1 | 3 | 3 |

The frozen pool contains 19 of the 24 target methods, at least one in 13 reports and all in 12. SQOOP-2779 and SQOOP-2864 have mapped targets yet no eligible target. Requiring a receiver path gains SQOOP-482 and loses SQOOP-474 and SQOOP-3082. Even a perfect promotion limited to reached targets could cover at most the four existing hits plus three additional cases in this setup. An undirected call path covers 14 reports and gives no direction of data transfer. The [library experiment](whole/DEPENDENCIES.md) substantially improves callable resolution without changing receiver ranks.

## Expanded method experiment

[The complete graph](whole/results/SQOOP-1400.all.tsv.gz) and [the ten-edge witness](whole/README.md#standalone-audits) motivated this rule. The parent sets a default in MySQLManager. The setter stores the argument on SqoopOptions. A getter supplies it to a later execute call. [The fix](https://github.com/apache/sqoop/commit/28f5aa03ba182a40e1609a02f389d490f9108147) removes the override. Object identity and actual branch execution are unknown. The last call in the witness is an expression in an observed method. The witness alone cannot establish the failing invocation.

[The ranker](atlas/project_rank.pl) keeps every explicit method record plus any unmatched earlier candidates. It gives new declarations a zero prior. It ranks the worst position of tied scores and assigns no credit for ambiguous label matches. Only non-root production methods receive the new bonus. Along the shortest values witness it adds 0.04 for a store followed by a load, a further 0.08 when the first edge passes an argument upstream of that store, then 0.18 more when the supplying expression is a literal or reads an uppercase identifier. The uppercase heuristic can mistake an ordinary variable for a constant. Other declarations retain their priors. Absence of a witness never excludes a method. Scoring finishes before loading the target table.

[The 4,955 predictions](results/project-1400.tsv.gz) include all 1,332 prior candidates and 3,623 newly considered declarations. [Worst-tie ranks](results/project-1400.csv) are 248 with the prior, 206 with a distance bonus on the extended pool, 33 with store evidence alone, 20 with argument evidence alone, 3 with the constant rule alone and 4 with the combined rule. The earlier distance rank of 184 used the smaller pool. Of the 4,955 methods, 139 meet the store condition, 72 also supply an argument, and ten also meet the constant condition. This is a **design case**. None of these ranks establishes improved independent recall.

## Replay

Run from research/graph-atlas. W contains bare mirrors named REPO.git and disposable outputs. The first checkpoint below uses just the Sqoop release. To extend it, append each additional disjoint build/rank pair to the awk inputs. The overlap check rejects duplicated cases across releases.

```sh
perl atlas/project_census.pl "$W" > "$W/census.csv" &&
diff -u results/project-census.csv "$W/census.csv"
LC_ALL=C awk -f atlas/project_gate.awk results/project-census.csv results/file-budget-past.csv results/file-budget-new.csv whole/results/sqoop-build.csv whole/results/sqoop-ranks.csv > "$W/sqoop-gate.csv"
LC_ALL=C awk -f atlas/project_gate.awk results/project-census.csv results/file-budget-past.csv results/file-budget-new.csv whole/results/new-build.csv whole/results/new-ranks.csv whole/results/past-build.csv whole/results/past-ranks.csv > "$W/new-gate.csv" &&
diff -u results/project-gate.csv "$W/new-gate.csv"
prove atlas/project_rank.t
perl atlas/project_rank.pl whole/results whole/results/sqoop SQOOP-1400 "$W/predictions.tsv" > "$W/ranks.csv" &&
diff -u results/project-1400.csv "$W/ranks.csv" &&
gzip -dc results/project-1400.tsv.gz | cmp - "$W/predictions.tsv"
```

The matched file-scope control still uses six logger methods, ten stack methods and 24 traversal steps. A census cannot undo an upstream truncation of roots or a depth limit. The new ranking accepts arbitrary recorded witness lengths. Any wider search must be compared separately with identical inputs and a coverage ledger for lost and recovered methods.
