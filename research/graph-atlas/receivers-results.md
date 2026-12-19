# Eighth evaluation on unseen projects

**8 of 28 difficult reports had a changed parent method in the first ten.** The estimated recall is 28.6%. At least 23 hits were needed for 80%. The [frozen constructor and buffer signals](receivers-protocol.md) did not change a single best-target rank relative to upstream. The [cloud replay](eighth-replay.md) is archived at [719b64d](https://github.com/moleus/cpg_rca/commit/719b64d04ce10eafdc43269b645de6a13713ddeb). The three extra development hits in 313 cases did not translate into an improvement here.

A hit requires at least one labeled method at worst-tie rank 1 to 10. Zero denotes absence. These labels come from a patch and can include incidental edits. Even a substantive hit does not demonstrate which state caused a production incident.

## What reached the ranker

The [population](results/receivers-population.csv) starts with 200 linked reports from eleven repositories. SQOOP-599 and MAHOUT-347 match after symptom normalization. Removing both leaves 198, with 17 unmapped, 89 unresolved, 27 in a logging method, 14 in the same file, six adjacent and 45 remote. Excluding exposed methods and applying the [strict rules](receivers-protocol.md) leaves 28 in seven repositories. The additional raw-frame check and the raw sensitivity both give the same 28. Unresolved and unmapped cases remain in the release. The score is conditional on this selection.

The [analytics](results/boundaries-analytics.csv) and [applications](results/boundaries-applications.csv) method indexes agree with javac on all 1,103 mapped spans in the clean population. Of 2,756 hunks, 867 are outside methods. Boundary parsing reported no syntax errors. In contrast, [all 28 partial compilations](results/virtual-new.csv) for data flow produced diagnostics. Method boundaries can be correct even when a binding is missing.

| Stage | Reports with at least one target |
|---|---:|
| Initial pool | 23 |
| Producer search | 23 |
| Handoff features | 25 |
| Value and carrier extensions | 25 |
| Existing tests | 26 |
| All labeled methods retrieved | 20 |
| Top-10, upstream | 8 |
| Top-10, initialized | 8 |

[Per-report audit](results/receivers-audit.csv) · [Raw ranks and predictions](results/receivers-test.csv) · [Paired comparisons](results/receivers-contrasts.csv) · [Mechanism reviews](eighth-reviews.csv)

The two retrieval misses were SQOOP-2779, where saved job arguments lose a schema option, and SQOOP-2864, where an unescaped column name enters generated Java. Existing tests added AIRAVATA-2822 at rank 20,532. Eighteen reports had a retrieved method below tenth place. All eight hits include a substantive change. Four have rank one. There were 7/26 hits outside all recognized frame files, 4/16 with one target and 4/15 with both restrictions. The two older controls mixed and producers had seven hits each. Each lost the same paired comparison by one report, with no evidence of a reliable improvement.

## Where the graph loses coverage

The [file selection audit](file-budget.md) distinguishes the ranked candidate set from the files actually passed to javac. It counts the first failed condition for each report. A graph omission does not delete the candidate from the ranker.

| First failure or outcome | Earlier 313, replay | New 28 |
|---|---:|---:|
| No target in pool | 32 | 2 |
| No retrieved target in compiler input | 171 | 17 |
| File present, no path even with widest roots | 63 | 5 |
| Path only after widening | 16 | 3 |
| Path already in receiver graph | 31 | 1 |

[Reachability by extension](results/virtual-summary.csv) and [the four automatic witnesses](results/virtual-new-paths.csv) explain the last two rows. With ancestors only there were zero eligible targets reachable in the eighth group. Adding receivers reached SQOOP-2349 through an isolation level, a possible change to a connection and its return. Abstract dispatch added CAY-1050 through the adapter null check and AIRAVATA-2290 through the returned task status. Collection mutations added no case. Widening frame roots added SQOOP-481. Widening logging roots added none. The constructor signal fired somewhere in one report and on no labeled method. No candidate had a matched buffer slot.

The first three reached cases already ranked in ten. Five current hits have no path even in the widest search. **Requiring a path would lose those five hits.** Keeping the current pool and scores and allowing only reached methods to increase gives an optimistic ceiling of 9/28. This follows from the union of current hits and reached targets. It is specific to these files, roots and search rules.

In SQOOP-481 the automatic witness starts at a null literal on line 194 and ends four edges later at a call on line 126. The [independent mechanism check](path-limits.md) followed a different, manually selected 13-edge chain from getColumnName on line 210 through a map to unboxing on line 174. The reported class version differs. This experiment explains a possible failure without earning a hit. The frozen rank was 61.

## More files and different ranking rules

[Results by budget and mechanism](results/file-budget-summary.csv) measure availability only. Keeping every current file and adding the best 5, 10, 20 or 40 files by maximum initialized score raises coverage from 9 to 11, 13, 17 or 20 of 28. On the earlier replay it goes from 110 to 154, 172, 197 or 222 of 313. Even the union of current hits with the largest of these budgets is short of 23 and 251 respectively. The extra files were not compiled in this diagnostic.

| Exploratory ranking | Earlier replay hits (gained / lost) | Eighth hits (gained / lost) |
|---|---:|---:|
| Initialized | 92 | 8 |
| Reduce same-file competition | 89 (6 / 9) | 8 (0 / 0) |
| File leaders first | 81 (7 / 18) | 7 (0 / 1) |
| Support from another method | 87 (3 / 8) | 8 (0 / 0) |

The leaders rule moved SQOOP-474 from 5 to 183. None of these alternatives replaces the frozen score. Compare [earlier rows](results/file-budget-past.csv) and [eighth rows](results/file-budget-new.csv).

## Project separation and related fixes

The [peer catalogue audit](results/eighth-lineage.csv) found no shared eighth repository, issue, revision or report digest among 9,066 reports. A repeat at [61aee52](https://github.com/moleus/cpg_rca/tree/61aee5224dc357846c9017a79742b81e2ff782aa/research/rca-evidence/advisor) found the same hard catalogue blob and the same 3,356 issue and repository pairs in the seven [advisor tables](path-limits.md#independent-data-check), with no shared key or repository. Sorting columns one and two including the header under LC_ALL=C gives SHA-256 d3312c930bbaf0b1693e2f391c091b346c14c9b5cbda3beb95ec84f8963d2dbc. The [source overlap audit](remote-replay.md#eighth-population) covers the earlier inputs. Project separation does not make reports within a project independent.

Sqoop contributed 4/15 hits. The other results were Calcite 1/1, Mahout 0/2, Tapestry 1/2, Cayenne 1/2, TomEE 0/1 and Airavata 1/5. Three [related pairs](results/eighth-related.csv) share an exact version of a modified production file at the same path.

* SQOOP-468 and SQOOP-474 both changed bounding queries in DataDrivenImportJob. The first fix is the second parent. Their ranks were 1 and 5.
* SQOOP-1400 and SQOOP-2787 start from the same MySQLManager blob. An [intervening change](https://github.com/apache/sqoop/commit/2de5c850ec4a3ce07ccdfe932ceac7171af7351a) restored that version. The ranks were 248 and 77.
* The JobTool output of SQOOP-2779 is the input to SQOOP-2896. The first was absent and the second ranked 254.

[Keeping just the earlier report in each pair](results/eighth-sensitivity.csv) gives 7/25, as does keeping only the later one. Excluding all six gives 6/22. Excluding Sqoop gives 4/13. Upstream and initialized agree in every selection. These are sensitivity checks, with no retroactive change to the primary score. Equal blobs cannot identify every related cause.

To verify [the 71 file pairs](results/eighth-blobs.csv), join to [the revision table](results/eighth-pairs.csv) by issue. Use the modified production Java paths from the parent-to-fix diff with rename detection off. Compare each parent and fix blob with the object at the corresponding revision and path. For each related pair, verify the earlier fix is an ancestor of the later parent with Git. The following check looks for every exact parent-to-parent and fix-to-parent match in the manifest, verifies the disjoint pair list and recalculates both models' outcomes.

```sh
awk -f atlas/related.awk results/eighth-blobs.csv results/eighth-related.csv results/receivers-audit.csv | diff -u results/eighth-sensitivity.csv -
```

## Cumulative first-time evidence

[The ledger](results/through-eight.csv) preserves the predictions from seven separate freezes on previously unseen projects with the common raw-frame exclusions. It is not a single model rerun. In [341 difficult reports from 41 projects](results/through-eight-summary.csv), there were **81 hits** (estimated 23.8%), 212 ranking misses and 48 absent targets. Of the hits, 80 included a substantive edit. Complete target coverage was 235/341. The outside-frame-file subset scored 68/289. The 80% target requires 273/341. No mechanism group met it. Validation and configuration had 25/66, conversion and schema 19/92, checkpoint state 7/33 and build dependencies 4/26.

A missing path is unsafe as an exclusion criterion. To test a new pruning rule, keep the full candidate list as a control, retain ambiguous branches and compare lost targets at each stage. Any future claim about the ranking gain from broader file selection needs actual compilation and fresh, project-disjoint cases. The earlier replay and the exploratory alternatives above cannot supply that evidence.
