# Additional path features in a trained ranker

Applied the [peer's fixed training recipe](../project-calibration.md) with one numerical thread. The [28-case control](results/ninth/development-calibration.csv) trains on the earlier 313. The [215 new inputs](results/ninth/ninth-calibration.csv) use all 341 earlier reports for training, with disjoint projects. The [independent summary](results/ninth/gate.csv) includes both the original and the additional comparisons. Primary conclusions use the frozen protocol in [NINTH](NINTH.md).

| Data | Initialized | Shape model | Path model | Shape fusion | Path fusion | Fusion gains / losses |
|---|---:|---:|---:|---:|---:|---:|
| Development, 28 |8|2|4|5|8|3 / 0|
| Ninth intake, 215 |36|10|7|30|30|3 / 3|
| Ninth primary, 32 |11|3|3|9|10|1 / 0|

The added paths restore three hits lost by fusion with the shape control on the 28. The same change on 32 gives just one win, LENS-433, where the initialized rank is 326 and the two fusions give ranks 36 and 2. Neither changed method has a standard receiver route within 24 steps. Both are connected by the wide root variant and by bidirectional calls. The candidate's own data path, other methods in its file, competition from other candidates and changes to the trained decision rule are different possible explanations. The learned path fusion remains below 11 prior hits. It also underperforms the prior on the intake.

## Exploratory mechanism check

Given this one known example, retrain the matched estimator to separate call-only features from the first four expression channels. Also train on each single channel, retaining the counts of reachable channels over the channels actually supplied. Dropping all seven channels recovers the shape control. Include a group with per-file and project coverage alone (no individual distance or reached channel counts) and a group with individual proximity and ranks but without aggregate file and project coverage. Keep the weights, sample, order, estimator, fixed prior and rank fusion unchanged. Reproduce the original two endpoints exactly. No hyperparameter search. Record all 215 ranks separately. Interpret the decomposition as an exploratory explanation of an observed change, not validation of a chosen winner.

## Matched retraining

[All ranks](results/ninth/channel-ranks.csv) · [Groups](results/ninth/channel-summary.csv) · [Primary changes](results/ninth/channel-changes.csv)

All 341 training reports contributed to 137,250 sampled rows. The two endpoints reproduced all 215 reference learned ranks and all 215 fusion ranks each. The 13 variants give 2,795 predictions, scored separately before and after fusion. The primary hits for shape alone after fusion are nine. The full model gives ten. Restricting the extension to calls alone also gives ten, expression relations give nine, and file and project coverage alone gives ten. With the log-only traversal features as the extension, this retrospectively inspected set has 11. No tested fusion beats the 36 original hits on the 215 inputs.

For LENS-433 the original two fusion ranks of 36 and 2 are reproduced. The call-only group gives rank 1 and the four expression channels give rank 20. Aggregate coverage without any individual path features gives rank 2. The individual distances without the three aggregate features per channel give rank 5. The same hit can therefore arise from very different combinations. Retraining changes the decision function for every candidate. A single observed improvement does not identify a causal path or justify preferring one of 13 models.

Reproduce from graph-atlas with the same inputs as the [peer calibration](../project-calibration.md). The last command checks the published ranking tables separately without refitting.

```sh
PYTHONPATH="$PWD:$PYTHONPATH" python3 -B whole/calibrate_groups.py "$W" whole/results/ninth
cd whole
python3 -B calibrate_groups.py
```
