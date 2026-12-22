# How many top ranks should a path be allowed to displace?

In [the reachability replay](whole/results/reach52/summary.csv), putting all methods with a data path first improves the aggregate count from 81 to 93 on 217 reports. It loses one of the three hits in the eight difficult reports, SENTRY-169 at rank 1 changing to 14. The separate group remains at 26 of 86 with four gains and four losses. Requiring a path drops the overall count to 50. The following split uses the repository column from [the same reports](whole/results/reach52/reports.csv).

| Group | Reports | Registered | Data first | Gains | Losses |
|---|---:|---:|---:|---:|---:|
| Repositories beginning with maven- | 82 | 37 | 48 | 15 | 4 |
| Separate projects | 86 | 26 | 26 | 4 | 4 |
| Remaining related projects | 49 | 18 | 19 | 3 | 2 |

## Fixed comparisons on previously opened cases

[The experiment](whole/prefix56.py) repeats the comparison on the 228 historical cases and the 217 recent cases. For the historical 145 difficult cases including 101 outside the archives, compare the distant order with its first five places protected and data paths next. Repeat on the recent eight difficult cases. Report both groups separately. These comparisons use already disclosed outcomes. The frozen experiment on the next ten cases is unchanged.

A method belongs to the protected group only when its worst tied rank is within the prefix. Keep protected or connected methods first and preserve original ranks within that group. The remainder keeps its relative order. No method is removed. If a tie straddles the protected boundary, none of its members has a guaranteed place, and the path may break that tie. A tie across rank ten is a miss. Positive data depth has no cutoff. The unmapped tail has no positive depth.

Check zero and eight protected places, the registered order, call paths, positive data paths where mixed calls are absent or at least three steps away, and a circular shift by half the declaration count. On the historical inputs also reproduce [the common order](specificity48.md), protect its first five and compare with simultaneous symptom and path shifts. The shift is a negative control. The historical and recent definitions of separate projects differ. Gains in a set dominated by one family need replication.

## Cloud run

Use the same historical LAB and per-wave exports as [the symptom replay](whole/CONSTRAINTS42.md). No Java rebuild is required. Set PYTHONPATH to the atlas directory and its whole subdirectory. Save the complete order hashes before joining edits within each wave. Verify the replay against the existing output in a fresh process. In the recent panel the unprotected registered arm must reproduce the archived path order for every candidate.

```sh
python3 -Bm unittest whole.test_prefix56
for wave in ninth tenth eleventh twelfth thirteenth fourteenth fifteenth sixteenth twentieth twentyfirst summary
do
  ATLAS_INTAKE="$wave" python3 -Bm whole.prefix56 "$wave" "$LAB"
  ATLAS_INTAKE="$wave" python3 -Bm whole.prefix56 "$wave" "$LAB" --verify
done
```
