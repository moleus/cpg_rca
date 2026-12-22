# How often does a method recur across failure reports?

Penalizing methods that other incidents ranked highly lost three hits and added none on 228 historical reports. The [preselected comparison](recurrent-plan.md) fell from **75 to 72**. The project sign-flip probability for the two-sided test is reported in the [full table](results/recurrent-summary.csv). The controls and subgroup contrasts are exploratory.

[Sealed orders](https://github.com/moleus/cpg_rca/commit/a3fd00d76201bdb604e575732baaca3fe75c1156) · [Evaluation](https://github.com/moleus/cpg_rca/commit/887b93a613f0641f59e802cfaff3c1744a817996) · [Incident pairs](results/recurrent-paired.csv) · [Per-edit features and ranks](whole/results/recurrent-transfer/edits.csv)

| Registered order or adjustment | All 228 | Distant or disconnected 145 | Difficult outside archive projects 101 | Near 83 | Disconnected 22 |
|---|---:|---:|---:|---:|---:|
| Original | 75 | 39 | 29 | 36 | 6 |
| Recurrence penalty | 72 | 37 | 28 | 35 | 6 |
| Recurrence reward | 73 | 37 | 29 | 36 | 5 |
| Shuffled penalty | 75 | 39 | 29 | 36 | 6 |
| Rare receiver route | 76 | 39 | 30 | 37 | 6 |
| Rare route and penalty | 74 | 39 | 30 | 35 | 6 |
| Distant preference | 58 | 44 | 32 | 14 | 6 |
| Distant preference with penalty | 58 | 44 | 32 | 14 | 6 |
| Best per report across all past and current orders with hindsight | 100 | 52 | 39 | 48 | 7 |
| Hits needed | 183 | 116 | 81 | 67 | 18 |

The last comparison uses labels to choose the most favorable list per report. It bounds selection among these particular lists. Reranking individual methods or supplying new evidence could exceed it. The difficult subset depends on where a fix landed. A live incident has no such indicator.

## What moved

The penalty lost CONTINUUM-1105, PIG-315 and PIG-416. The [Continuum notifier change](twelfth-reviews.csv) involves a method family present in all five other reports. Methods with recurring roles can have real defects. For the rare-route adjustment, only 34 of 1,027 edited declarations in 21 reports have the qualifying receiver signal. Both gained cases come from Continuum. DRILL-405 moves from 10 to 11. Evidence from peers can include later reports and overloads that share only a file and a name.

Only [LENS-703](ninth-reviews.csv) adds a hit to the [earlier union](distance-results.md). Its partition update writes an output format to the storage descriptor. Method 4651 improved from 11 to 10 under the distant preference with the penalty. Its own exposure was **zero**. The penalty moved a competitor. CONTINUUM-1105 dropped from 10 to 11 under the same change.

## Verification

The 3,648 receipts span 50,556,352 candidate positions. All 912 repeated baseline and distant rank hashes matched. The 14 single-report repositories kept both orders. The other 32 supplied at least one peer. The scorer was frozen before evaluation. The evaluation driver initially passed one extra argument to its reader. Removing it left the predictions and all sealed hashes unchanged. The [audit](atlas/recurrent_summary.pl) checks offsets, singleton controls, identity, exposure, route flags, both baselines and case minima over 2,054 model and edit pairs. Its paired tests flip all changes in a repository together. The original annotation is retained here for comparability. See [the nested edit check](enclosing-sensitivity.md).

```sh
perl atlas/recurrent_summary.pl | cmp - results/recurrent-summary.csv
perl atlas/recurrent_summary.pl details | cmp - results/recurrent-paired.csv
prove atlas/recurrent_summary.t
```
