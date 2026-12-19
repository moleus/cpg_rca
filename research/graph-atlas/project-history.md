# Which files changed together before a failure?

This is a diagnostic on the ninth data. The old rankings and all 32 primary patch reviews are known. Any improvement needs confirmation on other projects. It cannot replace the frozen comparison. The [experiment](atlas/project_history.py) uses the [same graph declarations and priors](whole/NINTH.md) and the [pinned chronology](project-limits.md).

Two methods can participate in the same behavior without a data path between them. For example, a schema writer and a separate reader may exchange bytes through a file. A history of edits to both components offers evidence of a shared contract. A common mechanical rewrite can create the same pattern. This approach treats history as a ranking signal and preserves the candidate union.

## What enters the score

Recompute the first-parent ancestor as of report creation from the declared parent in a non-shallow mirror. Reject a mismatched revision or timestamp. For each of 215 reports, use changed Java paths in first-parent commits during the preceding 365 days, excluding the report time itself. Compare merges to the first parent. Count paths as stored without rename inference. Decay the weight by half every 90 days and divide by the square root of the number of Java paths in that commit. The activity control sums this weight by file. The joint signal only counts commits touching another file that contains a matched original log or frame method. A file cannot link to itself. No message, author, day of the week, issue key or fix diff is a predictor.

For the edit control, compare the pre-report tree with its first-parent ancestor as of 90 days before creation. Require identical Java blob IDs at report time and at the pre-fix parent to transfer an added line number. Give credit only for an overlap with an explicit method range or prior candidate range. A deleted line, unsupported diff header or unavailable window contributes zero. The report-time tree approximates what ran. The final candidate inventory and baseline still depend on the pre-fix source, which can postdate the report. An older change may already contain an attempted fix. A prior test report from the same project could have affected the repository. This experiment supplies no proof of dynamic causation or train/test independence over time.

Rank every method by one over ten plus its worst-tie prior rank, using the whole sum in the denominator. An eligible production method outside the observed roots gets a bonus of 0.035 times the sum of two terms. The first is a binary recent edit. The second is joint weight divided by one plus joint weight. Compare each term alone and a separate activity control using the same saturating function. Keep all ties pessimistic. Require the exact prior Top-10 rank, pool and mapped-target count on every record. Report paired gains and losses on the 32 primary reports, including the 30 unique and the 26 outside frame files. Also report all inputs with unresolved and unmapped cases retained.

## Replay in the cloud

Use the full bare ninth mirrors, published paired projections and Git with support for --since-as-filter. Run from the atlas directory. The [tests](atlas/test_project_history.py) exercise a dated Git fixture, post-report divergence, a false ancestor, insertion and deletion intervals, role exclusions, and worst ties. The commands below are the execution plan. The initial checkpoint has only passed static checks.

```sh
python3 -Bm atlas.test_project_history &&
python3 -Bm atlas.project_history "$W" > "$RUN/ninth-history.csv"
```
