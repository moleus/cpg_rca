# Historical policy lock

The [specified comparison](../fifteenth-inputs.md#locked-comparison) selected **fusion** on 79 known reports. This is a development result. The subsequent independent test has not started at this checkpoint. The operational target of at least four fifths would require 64 hits on a cohort of this size.

The arms below appear in the fixed tie-breaking order. Each [development rank](results/transfer/development.csv) is the worst tied position of the best mapped edit among all candidates. The 79 pools from eight projects include 1,417,292 entries. The initialized prior already uses graph information. This experiment cannot isolate graph structure against text alone.

| Arm | Top 1 | Top 3 | Top 10 | Gains / losses vs initialized | MRR@30 |
|---|---:|---:|---:|---:|---:|
| supplied | 6 | 10 | 23 | 2 / 1 | .13333 |
| initialized | 9 | 11 | 22 | — | .15916 |
| flow | 7 | 13 | 19 | 3 / 6 | .14213 |
| mass | 7 | 12 | 19 | 1 / 4 | .14229 |
| boundary | 6 | 12 | 21 | 1 / 2 | .13205 |
| body_mass | 6 | 13 | 23 | 2 / 1 | .14011 |
| body_boundary | 7 | 12 | 24 | 4 / 2 | .15056 |
| **fusion** | 8 | 13 | **25** | 4 / 1 | .15870 |

Fusion sums 1/(10 + rank) over supplied, graph mass and body boundary. All three use worst tied ranks. It gains DRILL-3245 (12 to 10), PIG-174 (36 to 10), PIG-416 (19 to 9) and SCM-216 (15 to 10), losing DRILL-4964 (5 to 11). The result depends on the cutoff. At eight positions the two methods both hit 20, at nine fusion hits 22 versus 21. At ten the exploratory paired project sign-flip p is .50 before accounting for selection. These data offer little evidence of a stable improvement.

## Integrity and replay

[Policy](results/transfer/policy.json) · [Score hashes and tie blocks](results/transfer/cutoffs.csv) · [All changed hit decisions](results/transfer/changes.csv) · [Graph weights](results/any-edit/future/weights.csv) · [Body weights](results/body/future/weights.csv)

The development models were fitted to 153 reports. The separate transfer coefficients used all 232 historical reports. Policy SHA-256 is `1cd0afaa2bb0cddff9a19f74c27ec7eed6595a5b9c2fb36d4e1844230f7d9ef6`. It binds the following files with paths relative to whole/results.

```text
8644971586df8e443da03d854aa82a06c5e31fc2369b6f69b0b50d11dca76ea5  transfer/development.csv
932484a182e1d835973ea0342df911b748db003e4588242eecd726abbe83782c  any-edit/future/weights.csv
3cc20ca27a1f2503b90ce7581b6f08ef2397ab7d411684de244a26cfdd06262c  body/future/weights.csv
```

From the atlas directory use the [body cache and numerical environment](BODY-SIGNAL.md#cloud-replay). Run calibration in a disposable copy. The final command alone verifies saved results without fitting.

```sh
(cd whole && python3 -Bm unittest test_transfer test_choice test_any_edit test_body_signal) &&
python3 -B whole/transfer.py calibrate "$BODY_CACHE" whole/results/transfer &&
python3 -B whole/verify_transfer_lab.py transfer "$BODY_CACHE"
```

The verifier reconstructed 632 ranks and all 34 changes in hit decisions. It shares the graph feature builder, reconstructs the body transform, masks and cumulative tie counts separately, and checks prior and supplied against both archived choice cases and the original audit. It compares all fitted arms to their own case tables. Fusion has no earlier independent case archive, so its score and ranks are recomputed from the individual candidate rankings. All 79 matched for each arm. No new intake data enter this calculation.
