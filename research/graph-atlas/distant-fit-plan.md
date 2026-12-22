# Cross-project correction for distant fixes

This is an exploratory follow-up. No result from it can replace the two [prospective orders](twentieth-inputs.md). Its design uses prior results and the twentieth intake's input diagnostics. The registered base and a selection of older strategies have already been studied on the historical cohort. Only the new correction excludes the scored repository from training. The 101 archive-disjoint difficult reports remain historical cases.

## Hypothesis

A useful writer can have a short data path in a method with no call path. The file around the method may also be informative when a sibling has such a path. Test these cases without excluding methods with weak or missing data. Compare graph structure alone, flow alone, their combination, a control trained on all cases, and a negative control that moves every training target halfway around its own candidate table.

## Design

1. Replay the full ninth through sixteenth waves. Require 228 historical cases and 3,159,772 candidate rows. Check both historical base orders and both distance orders against their receipts across the whole pool. Recover distances from all-view graph streams. Compute [features](atlas/distant_fit.py) before loading any labels. Paths identify file groups only. No raw names, paths, report IDs, family, repository or difficulty indicator are features. The constructor bit compares a method with its file stem.
2. Fit on other repositories. Each report contributes equal mass distributed uniformly over its own labelled methods. There are 1,027 historical labels under the original convention. The main correction uses only the 145 difficult training cases less the held-out project. It scores *every* case in the omitted project, including near cases. The negative control preserves the number of labels in each training report. Hold the model fixed across every report in one repository.
3. Start with score `-log(5 + distant_rank)`. Use a single Newton step on the mean conditional log likelihood, adding 0.05 to the diagonal of the mean feature covariance. The gradient is the mean observed feature vector minus the mean under the starting softmax distribution, averaged over reports. Keep coefficients and training membership digests for every fold. Report all fits and controls. Never use a held-out label to choose the fit or break ties.
4. Save full-order hashes, per-edit ranks, report minima and gains and losses against the frozen distant order. Use worst tied rank at ten. Separate disconnected, distant, near, archive overlap and mechanism strata. A gain in one group can have a cost elsewhere.
5. For a secondary twentieth-intake check, train each fixed policy on its entire applicable historical set. Require disjoint repository names and verify all 78 sealed orders and distances before predictions. Also test promotion of methods in [qualified production files](type-anchors.md) while preserving the previous order within tiers, with a circularly shifted mask for comparison. Missing or ambiguous gold with no unique mapping gives a miss. Keep the 39-report and 28-report denominators visible even when the primary subset is small or empty. No fitting on intake 20.

## Reproduction

Run in the cloud atlas environment with the validated historical graph caches and the reproduced twentieth orders. Use fresh output folders. For a published run, use only the verification commands. Python must have assertions enabled.

```sh
export PYTHONPATH="$PWD:$PWD/whole"
python3 -Bm unittest atlas.test_distant_fit
python3 -Bm atlas.distant_fit_replay "$W"
python3 -Bm atlas.distant_fit_replay "$W" --verify
python3 -Bm atlas.distant_transfer
python3 -Bm atlas.distant_transfer --verify
```

The [historical runner](atlas/distant_fit_replay.py) writes to `whole/results/distant-fit`. The [transfer runner](atlas/distant_transfer.py) writes to `whole/results/fit-transfer20`. Both require intact pools and use a single numerical thread. The transfer runner keeps receipts in memory before grading. It provides a reproducibility check only, with no prospective publication barrier.
