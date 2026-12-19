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
