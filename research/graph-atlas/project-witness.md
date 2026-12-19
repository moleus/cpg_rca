# Can an existing test connect a symptom to an off-stack method?

A log may describe an action that a test already exercises on a different call path. The investigation of [cached lookups](project-cache.md) and [input escaping](project-actions.md) motivates looking for such actions before the fix. This experiment uses only pre-existing source. No test is executed and a related test does not establish a failing input.

## Frozen comparison

Use the [eleventh primary population](eleventh-inputs.md) with initialized plus the test bonus as the primary ranker. Compare it to initialized alone. The ninth and tenth groups are retrospective controls. Score the same complete pool in every variant. Report wins and losses, counts of reports with evidence and with a promoted target, as well as the unique, outside-frame and non-Qpid subsets. Report distance, test plus distance, lexical and rotated controls separately. No retraining or choice of the best variant after opening the new scores.

1. Extract only the archived recognized log lines from each report, with the original 2,000-character line rule. Omit title, prose, tests added in the fix, post-fix code and patch. Build the [complete parent graph](atlas/test_witness.py) with the original roots. Check its digest, method count, parse count and resolved call count. Abort on discrepancy.
2. Enumerate source spans in test paths for test-prefixed methods or supported JUnit annotations. Extract identifiers and camel-case components from the span, including strings and comments. Ignore common terms. The [retrieval code](atlas/witness.py) requires two distinct matching terms, each present in at most a quarter of the test spans. Terms can be correlated. Use the matched share of inverse document frequency, normalized for length. No test name is taken from a Jira field.
3. Transfer the score only across a compiler-resolved call from the test to a production declaration. Divide by the square root of the number of distinct such callees. Take the maximum per declaration. Give 0.20 times this evidence to candidates strictly above half the maximum and strictly above the fourth score. This allows at most three promotions and abstains on crowded ties. No candidate is removed.
4. Rotate test affinities by one declaration within each file, retaining singletons, to check the contribution of the specific call. Separately match log terms directly against production source, using its own frequency distribution. Both controls use identical bonus and tie rules. Only after selecting all proposals, load labels and reproduce initialized and distance ranks before scoring.

An additional diagnostic, specified after the historical bonus bound and before running this experiment, puts all selected methods first in decreasing evidence order, breaking ties by prior score. This removes any cap on the size of their promotion. It can displace an existing hit. The oracle control counts the union of prior hits and reports with a selected target. It is not a prediction. Neither changes the primary comparison.

A test can cover the wrong scenario and dependencies can prevent call resolution. A test file with one eligible method cannot distinguish true from rotated assignment. The dynamic [probe controls](whole/ELEMENTS.md) are a different experiment.

## Cloud replay

After each [graph run](eleventh-inputs.md#eligibility-and-graph-controls), keep its prior features and targets, roots, eligibility and prior-audit CSVs, Git objects and Jira cache under W. Use the same JDK and environment variables as for that run. The temporary observer uses an isolated class directory and streams only the added resolved call rows. Do not retain raw logs or test source.

```sh
python3 -Bm unittest atlas.test_witness_controls
for wave in ninth tenth eleventh
do
  ATLAS_INTAKE="$wave" python3 -Bm atlas.test_witness "$W" || exit 1
done
```

Copy witness.csv and witness-links.csv from each prospective output directory to its corresponding whole/results subdirectory. Reports with no evidence remain in the denominator. The witness table uses compiler method positions and scores, without raw issue text.
