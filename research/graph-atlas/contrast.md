# Can evidence from a particular line displace a generic helper?

The [half-weight bonus](bonus-ceiling.md) cannot bring an edit from rank 1,000 into the first ten. The new [ranker](atlas/contrast_rank.py) tests two routes to a direct nomination. It leaves every candidate on the list. This is a retrospective experiment on earlier projects. It leaves [trial 19](nineteenth-inputs.md) unchanged.

## Comparison

Use the [original PathMass credits](path-mass.md), with the original quantization and observation masks. For each of the exact-line, wide and call channels divide each eligible method's credit by the total eligible credit in its channel. An empty channel stays zero. Eligibility requires a production declaration without a root role. Let E, W and C be the resulting shares and let b be the reciprocal of the number of eligible declarations, or one when empty.

* A method receiving a large share from observed positions may owe it to traffic from many other calls in those methods. The source nomination uses E divided by the square root of W + b.
* If the call graph suggests a method despite little data support, it may expose a route through an unobserved mechanism. The call nomination uses C divided by the square root of E + W + b. This can also favor a generic helper. The comparison measures that risk.
* Each route nominates its unique positive winner. A tie or no positive credit produces no nomination. Move the union to the front, preserving the original order and all ties within each group. A shared winner takes just one place. A winner already among the first ten receives the same treatment. No extra slot is filled in compensation.

The primary contrast is the union of the two nominations against the registered order. Compare each nomination alone, unadjusted winners of E and C together, and the original agreement formula with half and full weight. Repeat with initialized as a secondary base. Recheck every original rank and every half-weight rank. Share a report count only within a fixed panel. Separate 14 development reports by intake, and give the 228 historical reports with the 157 archive-disjoint reports as a subset. Also give the behavior sensitivity for intake 17. Credit a report if its best uniquely mapped edit has worst tied rank at most ten. Keep all failures, empty behavior labels, losses and displaced hits.

The original rankings and the results for 14 development reports were available when this comparison was written. No contrast result informed the rule. A higher retrospective count still requires a new project trial.

## Cloud replay

Use the [PathMass replay](whole/MASS-REPLAY.md) environment, including the verified per-snapshot credit files under PMROOT on temporary storage. The [replay](atlas/contrast_replay.py) checks candidate order, credit digests and both baseline ranks. A temporary file stores new ranks until the end of each run. Its size in bytes is 56 times the candidate count. Receipts commit to complete scores and ranks, candidate counts, entries into the first ten and chosen IDs.

```sh
export PYTHONPATH="$PWD:$PWD/whole"
python3 -Bm unittest atlas.test_contrast_rank
python3 -Bm atlas.contrast_replay dev
python3 -Bm atlas.contrast_replay transfer
```

Publish the receipts in whole/results/contrast-dev and whole/results/contrast-transfer before evaluating their respective panels. For each panel, set RECEIPT to its verified 40-character commit. The second pass reproduces every receipt before reading the historical labels.

```sh
python3 -Bm atlas.contrast_replay "$PANEL" "$RECEIPT"
```
