# Is proximity useful after accounting for the number of promoted methods?

## Supplement specified after seeing the line results

The prior lost four hits and registered lost ten on the 228 cases under line_two. The isolated tier was empty there. Keep all earlier rankings and reporting unchanged. Investigate whether a forced tier of this size could displace even more hits if assigned at random. This is a mechanistic control on an explored dataset. Do not select any new score or threshold.

For each of the 228 reports, keep the production set, the number k of production methods at exact distance two, all scores and ties. Choose exactly k production candidates uniformly without replacement. Give these the same absolute priority as line_two. Compute the exact report-level probability of at least one Top 10 edit by counting combinations, with the same worst-tie convention. Compare expected hits, gains, losses and the upper tail of the hit count to observed line_two for each base. The conditional randomization distribution assumes independent draws across reports, it does not model independent bugs or new projects. Also give the expectation for randomly ordering the complete candidate list. Keep the 157 cases with no archive overlap separate and show k from 1 to 9 versus at least 10. Show separately how many two-step candidates remain when excluding each of the other two paths. Do not adjust the rule.

Check exact counts by exhaustive enumeration on small pools including partial production masks, empty labels, several targets, tied scores and every legal tier size. Verify every score and tier hash against the seal. Use only saved pre-fix features for the selection. The target indices are used only to count correct answers.

## Results

[Per-report probabilities](results/line-transfer/random.csv) · [Expected hit counts](results/line-transfer/random-summary.csv) · [Combinatorial count](line_placebo.py) · [Exhaustive tests](test_line_placebo.py)

Forcing a close-method tier can erase information already present in the base. In 38 reports the tier occupied the entire first ten places. Those 1,091 promoted methods contained zero edited keys. This accounts for ten of the eleven losses on registered and four of the five on initialized. The other 66 active reports had 273 promoted methods with five edited keys in four reports. Three of the four reports already had Top 10 hits on both bases. Only DRILL-802 entered Top 10. Across the 66 there was also one loss on each base. No advice to cap the tier is inferred from this retrospective split.

| Base and sample | Base hits | Actual line_two | Expected if promoting the same number at random | Conditional upper tail |
|---|---:|---:|---:|---:|
| Initialized, all 228 | 63 | 59 | 57.184 | 0.0143 |
| Registered, all 228 | 75 | 65 | 64.265 | 0.2342 |
| Initialized, no archive overlap, 157 | 47 | 44 | 43.129 | 0.1222 |
| Registered, no archive overlap, 157 | 53 | 48 | 48.138 | 1.0000 |

Against a random tier, graph selection preserved some useful information on initialized. Its advantage against that particular control is too small to offset lost base hits. The result also weakens when excluding archive overlap. A uniform random permutation of every candidate, ignoring both the existing ranking and production filter, would yield only 1.744 expected report hits across 228. That weak reference answers a different question.

### Why the isolated tier was empty

The 1,364 production methods at exact distance two were all reachable from the raw method calls or logger calls. Removing methods reached by the deep receiver walk alone left 15. Requiring absence from raw_methods already removed all 1,364. The overlap restriction left 530 two-step methods with the same complete coverage by raw_methods. This explains why the extra exclusion did not replicate the EAGLE-491 mechanism. The control does not distinguish an exact path from a longer path to the same method.

### Calculation

For k below ten, any promoted target is a hit. For subsets without one, the best original target can tolerate at most ten minus its worst rank promotions from below its tie. For k at least ten, partition the favorable subsets by the score of the best promoted target. Count subsets with one to ten promoted methods at or above that score, at least one promoted target tied at it and no higher promoted target. Divide the favorable count by the number of subsets. Calculations use exact integer counts and floating point probabilities. Summing a convolution of Bernoulli distributions gives the upper tail. The distribution is normalized against floating point roundoff. These unadjusted tails describe only the artificial assignment experiment and do not test improvement over the original score.
