# Which methods crowd the first ten positions?

[Input lists](whole/results/any-edit) · [Bound checks](atlas/leader_bounds.pl) · [All counts](results/leader-bounds.csv) · [Complete-pool comparison](whole/diversity.py)

DRILL-3245 illustrates a failure of the initialized ranking. All ten slots went to methods named `clear` or `clearForeman` in BitControl.java and UserBitShared.java. Both edits are in AggregateErrorFunctions.java. They are two distinct methods named `setup` in different nested classes. An exact tie or a repeated name does not make two declarations interchangeable. The [patch](https://github.com/apache/drill/commit/287f52db0bd0125e0ad1b3408f22775224ee9494) changes both throws.

## What an ideal choice within the leading files could recover

Each entry counts reports where at least one of the ten methods shares the indicated property with an edited method. Use the full path for file and its immediate parent for directory. A directory can contain unrelated classes. The same file and method name can still denote different overloads, classes or spans. No public cutoff in these 456 lists straddles rank ten. The check rejects a change to that assumption.

| Top ten list | Exact edit | File and name | File | Directory | Name anywhere |
|---|---:|---:|---:|---:|---:|
| Initialized, 79 | 22 | 22 | 27 | 37 | 25 |
| Flow, 79 | 19 | 19 | 23 | 41 | 21 |
| Mass, 79 | 19 | 19 | 25 | 42 | 22 |
| Boundary, 79 | 21 | 21 | 24 | 39 | 24 |
| Initialized, 114 including those 79 | 34 | 34 | 42 | 59 | 42 |

On the 79, perfect method selection inside the initialized leading files could add only five hits. Even perfect selection within those directories falls short of 64. These bounds apply only when new candidates must stay in the indicated groups. They give no general limit on a search over the whole project.

## Moving repeated entries later

In 56 initialized misses on the 79 there is a strictly lower scoring method from a file already represented in the first ten. The same holds for a repeated file and name in 21 misses. Removing the lower members of each group from consideration would also risk three current hits for files and one for file and name. A vacant position does not guarantee that the next method is right.

The retrospective test ranks all 3,112,923 candidates in the six difficult groups by both initialized and supplied. Give priority to every method that ties for the highest score in its group, then order all followers by their original scores. Compare file, file and name, name alone, and directory. In a separate variant also protect every method originally at worst tied rank five or better. Preserve ties within each priority level. Check the ranks again by counting the members of both priority levels up to each old tie boundary. The source graph, file inventory, candidate set and registered fifteenth-wave policy remain unchanged.

```sh
perl atlas/leader_bounds.pl > "$W/leader-bounds.csv" &&
cmp results/leader-bounds.csv "$W/leader-bounds.csv" &&
(cd whole && python3 -Bm unittest test_diversity && python3 -B diversity.py results/diversity.csv)
```

## Results of reordering every candidate

[Per report](whole/results/diversity.csv) · [Paired totals](results/diversity-summary.csv) · [Checks](atlas/diversity_check.pl)

All 232 reports keep the original candidate counts. With initialized scores, 46 of the earlier 153 and 22 of the later 79 were hits before reordering. Both groups had already been studied. These are exploratory results.

| Grouping | Protected ranks | Earlier hits | Later hits | Gains across both | Losses across both |
| --- | --- | ---: | ---: | ---: | ---: |
| Directory | None | 35 | 17 | 7 | 23 |
| Directory | 1–5 | 46 | 19 | 6 | 9 |
| File | None | 42 | 23 | 9 | 12 |
| File | 1–5 | 46 | 24 | 6 | 4 |
| Name | None | 47 | 23 | 4 | 2 |
| Name | 1–5 | 47 | 23 | 4 | 2 |
| File and name | None | 46 | 22 | 1 | 1 |
| File and name | 1–5 | 46 | 22 | 1 | 1 |

In DRILL-3245 eight of the original ten were from one file. Giving other files priority moved the target from 12 to 4, or 7 with protection. The same change pushed the [cache helper in DRILL-4964](body-gaps.md) from 5 to 17,412 unless protected. Protection still lost MPMD-320 at rank 8. With supplied scores the protected file variant lost five and gained two out of 232. Repetition can reflect several genuine participants in a single failure. No variant was substituted into the locked evaluation.

```sh
perl atlas/diversity_check.pl > "$W/diversity-summary.csv" &&
cmp results/diversity-summary.csv "$W/diversity-summary.csv"
```
