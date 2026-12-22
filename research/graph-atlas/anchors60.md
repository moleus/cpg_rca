# Which candidates appear only after changing stack roots?

The [edit review](behavior57.md) suggests a specific failure mode. An observed expression can read state without an explicit method call. Standard searches start at calls and throws. The existing [exact line and broad method projections](whole/Extra.java) use alternative observed stack coordinates with the same log roots. They are capped at 24 steps. The ordinary receiver projection is unbounded. A difference between these projections can involve frame resolution as well as implicit operations. A shortest path proves static reachability only.

This experiment reuses the 445 opened full orders from the [prefix test](whole/PREFIX56.md). The same inventory fixes the denominators. No rank or file cutoff is applied. The comparison is retrospective, with earlier [line failures](whole/LINE-PLACEBO.md) and some recent cases known.

## Rule before replay

Compare the distant order against **bridge**. Mark a production method outside the observed log and frame methods with mixed call depth at least three or absent if it has no ordinary receiver path and either alternate projection reaches it. For m marked methods, multiply (worst rank + 5) by m for a marked candidate and by m + 10 otherwise, smaller first. This gives a larger boost to a small group of newly reachable methods. Keep every candidate and take the last position in each tie. Empty masks preserve every rank.

Ablations restrict the new path to the exact line, the broader method, or an exact line without a broad path (contrast). The repeat arm uses overlap with the ordinary search. Shift rotates the bridge flags halfway among eligible methods in declaration order, keeping the count. Compare gains and losses on historical 145 hard reports, the 101 historically separate hard reports and the eight recent separate hard reports. Also retain all 228 and 217 and per-edit distances for diagnoses. No variant is chosen from the test outcomes.

## Replay

From this directory use the [previous environment and historical graph cache](whole/PREFIX56.md) and the [two verified private exports](whole/ROLES57.md). All Python and Java computation runs on the cloud worker. The script checks compressed hashes, full orders, distance vectors and prior direct edit ranks. Existing outputs must match on repeat.

```sh
python3 -Bm unittest whole.test_anchors60
for w in ninth tenth eleventh twelfth thirteenth fourteenth fifteenth sixteenth
do
  python3 -Bm whole.anchors60 "$w" "$LAB"
done
python3 -Bm whole.anchors60 twentieth "$ST20/whole/results/twentieth/methods.tsv.xz"
python3 -Bm whole.anchors60 twentyfirst "$ST21/whole/results/twentyfirst/methods.tsv.xz"
python3 -Bm whole.anchors60 summary
```
