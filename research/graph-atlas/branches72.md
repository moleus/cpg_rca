# Which paths through callers carry a useful signal?

The [producer screen](whole/results/producers66/summary.csv) marked 9,539 methods across 145 difficult reports. Two marked methods were direct edits. In ODE-65 one went from 5,786 to 5,066. In FALCON-1052 one went from 1,318 to 717. Neither entered the first ten. The [per-arm counts](whole/results/producers66/counts) show that the producer rule admitted zero new candidates to the first ten in this group. A smaller multiplication factor alone cannot supply evidence for the other edits.

A logger and a producer may lie on two branches of a common caller. Two otherwise unrelated callers can also meet through a common utility. [The direction audit](directions67.md) describes the possible paths. Test whether the number of branches competing at each step helps prioritize one producer over another. This retrospective test uses the same eight historical groups and every candidate in the [original orders](whole/ANCHORS60.md). It leaves the prospective comparison untouched.

## Rule before evaluation

1. Reconstruct the stored first shortest mixed-call tree P7 and match every graph, tree, order, distance and attribute digest to the earlier receipts. For each production vertex count its production children in the tree. Each production root starts with weight one. Pass its weight to each production child multiplied by the number of production children of that parent. Stop sharing weight down any branch through a test. Keep every method in the final candidate pool.
2. Use the same support as the production comparison in experiment 67. Require a production path of length 3 through 24, no observed role and no positive ordinary receiver distance at any depth. Check support counts per case and membership for every labeled edit. The P7 walk is an archived feature. Other shortest walks, larger depths and the true number of neighbors in the full graph are outside this feature.
3. Compute a cost for each supported method by multiplying its weight by path length and then by four for each turn from callee to another caller (D followed by U). A shared helper is a weaker clue under this hypothesis. Four is a fixed exploratory penalty. Lower costs rank earlier. Ties take their last place. Use unlimited precision integers.
4. Sort the complete pool by the lower of twice its original worst rank and three times its route rank. Unsupported methods receive only the first value. Resolve ties pessimistically again. Compare to removing the turn penalty, distance alone on the same support and a halfway rotation of the route ranks among eligible production declarations, including unreachable ones. A rotated rank retains the same count and ties.
5. The primary comparison is branch against distant. Report gains and losses on all 145 difficult reports and the 101 historically separate reports, then all 228. Count a miss when no target is mapped. Do not select an arm based on results. A good static path cannot establish which branch ran, when a value was written or whether an edit affected the failure.

## Replay

Run on the same cloud worker and original private lab as [experiment 67](directions67.md) after verifying its published receipts. Use fresh output directories for each run.

```sh
set -eu
export PYTHONPATH="$PWD:$PWD/whole" OPENBLAS_NUM_THREADS=1
python3 -Bm unittest whole.test_turns67 whole.test_branches72
for out in "$A" "$B"
do
  for wave in ninth tenth eleventh twelfth thirteenth fourteenth fifteenth sixteenth summary
  do
    ATLAS_INTAKE="$wave" python3 -Bm whole.branches72 "$wave" "$LAB" "$out"
  done
done
diff -qr "$A" "$B"
```

[Implementation](whole/branches72.py) and [synthetic cases](whole/test_branches72.py). Each wave saves order hashes before joining the previously opened edits. The comparison never consults new projects or personal report information.
