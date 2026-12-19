# Whole-source replay of 313 earlier reports

This is development data from 34 repositories. The 89 diagnostics in [SAMPLE](SAMPLE.md) and 35 IoTDB reports in [the bundles](PACKS.md) are subsets. The 28 eighth reports and 215 ninth reports are separate. A positive label is a method changed in a linked fix. For this comparison only, leave the prior pool unchanged. The more demanding ninth experiment also expands the ranking pool.

| Input | Parsed Java files | Declared methods | Reports with a mapped target | Reached at 24 steps | Reached in pool | Top-10 |
|---|---:|---:|---:|---:|---:|---:|
| Original selection |5,289|94,936|111|42|42|89|
| Production predicate |477,668|4,425,524|313|154|143|89|
| All Java |727,103|6,223,720|313|156|144|89|

[Build counts](results/past-build.csv) · [Errors](results/past-errors.csv) · [Ranks](results/past-ranks.csv) · [Summary](results/past-summary.csv) · [Paired uncertainty](results/past-contrasts.csv) · [Per-project totals](results/past-projects.csv) · [Failure stages](results/past-gates.csv)

The full graph has 146,943,596 value nodes, 201,439,782 expression edges and 17,198,217 explicit source call links. Counts repeat the same files at different revisions. Of 37,821,193 syntax calls and object creations, 17,503,643 resolve to an explicit project method, 11,509,349 to another executable element, 8,755,280 lack one and 52,921 are unvisited by the expression visitor. The compiler reports 6,781 syntax errors and 11,322,000 attribution diagnostics with the incomplete classpath. Source coverage does not guarantee sound resolution. [Two dependency exceptions](RECOVERY.md) are retained in all three scopes. OAK-6972 was rerun on its own after a worker was killed under memory pressure. No reports are dropped.

## Where the improvement stops

* Moving from selected to all Java raises receiver path coverage by 114 reports with no reversals. The change is +36.42 percentage points with a project bootstrap range of +28.79 to +44.02. Three new Top-10 hits replace three old hits. The change in Top-10 is zero with a range of −1.71 to +1.43 points. No benefit of equal magnitude to the coverage improvement was observed.
* With all Java, the initialized ranking has 92 hits. Adding the fixed receiver distance bonus gives 89, with one gain and four losses. The paired change is −0.96 points, bootstrap range −2.35 to +0.39 and project sign flip p = 0.375. Top-1 improves from 28 to 29 and MRR@30 moves from 0.1470 to 0.1522. These endpoints need separate interpretation. The initializer already includes earlier graph features.
* Removing every candidate without a receiver route gives 57 hits, gaining 11 and losing 46 versus the initializer. The decline is 11.18 points with a bootstrap range of 4.94 to 18.62 points and project sign flip p = 0.00172. The hard filter would discard some correct answers. These are exploratory comparisons.
* In 32 cases no target is in the original pool. In 137 more at least one target is mapped in the pool but no eligible path is found. The remaining 144 include 97 misses by the initializer. A perfect intervention restricted to promoting reachable in-pool targets, with every prior hit retained, would yield at most 189/313. This is a label-informed upper bound for that intervention.

Use [the recovery commands](RECOVERY.md) for the full input set. Then score all projects and rerun the independent checks below. The checker reconciles 939 builds, 10,329 ranks and 4,561 paths. The two offline commands require only the [features](results/past-features.tsv.gz), [targets](results/past-targets.tsv.gz), [paths](results/past-paths.tsv.gz) and CSV tables.

```sh
python3 -B score.py --cohort past --repaired "$RUN/repaired"
python3 -B verify.py past
python3 -B inference.py past
```
