# What if the graph can select a file but not a method?

[Exact controls](chance.py) · [Ninth per-case probabilities](results/ninth/chance.csv) · [Paired inference](results/ninth/chance-summary.csv)

This diagnostic isolates distance as the only ranking signal once logging and stack methods have been selected. It differs from adding a small distance bonus to an existing ranking. It uses no historical score. The application cannot know in advance that the right answer lies outside the matched methods. The hard subsets are conditional evaluations only.

Use the same expanded pool with unique target mapping. Sample without replacement. Stop after ten reviews or after exhausting reached methods. Average over all permutations of equal-distance candidates at the boundary. All fractions below are expected numbers of reports with a hit, so they need not be integers. In the table, after is the distance-only ranker. Before is the indicated control. Paired project p is the two-sided exact sign flip over project totals. Confidence bounds use 20,000 draws of entire projects. The separate tests are exploratory.

* Random reviews ten methods from the full pool. Same budget uses the exact number returned by the graph. Root files samples up to ten methods from the union of files containing a role. A role is a method matched by the capped logging or stack inputs.
* Selected files first draws the graph's ranked file slots, with multiplicity. Conditional on the slots, sample the same number of methods per file from that file's entire pool. For a file with N methods, G targets and k slots the miss probability is C(N−G,k) / C(N,k). For each file with a fixed slots and b candidates on the rank boundary, multiply the miss probability for a+j by C(b,j). Convolve these coefficients up to the number of unfilled slots and divide by the number of boundary subsets. Subtract the result from one. The [small exhaustive check](test_quality.py) enumerates every file tie and method subset.
* Direct reviews up to ten matched role methods uniformly. Indirect removes these methods from consideration, retaining all original paths to other candidates, then fills up to ten by increasing distance. No direct label is an additional retrospective diagnostic over reports without a mapped target among the roles. Its membership cannot be used at inference.

## Ninth diagnostics

For 32 primary reports a random ten gives 0.331 expected hits. Drawing from matched files gives 0.663. Preserving graph-selected file slots gives 1.828. The graph gives 2.606. The advantage over file slots has a project sign p of 0.25. We reproduced the earlier random and distance-only probabilities for all 215 reports to within 1e-8.

On 215 reports, distance alone scores 112.24. Uniform review of just the initial matched methods already scores 106.57. On 105 reports without a directly matched target, distance alone gives 5.52 against 5.89 preserving graph-selected files and 6.80 sampling matched files. Removing initial methods before ranking increases the distance-only result to 11.12 on those 105, but decreases the whole-intake result to 22.13. On the primary 32 the same exclusion gives 4.36 instead of 2.61. Knowing which group an incident belongs to requires a label.

## Tenth check

Before reading the tenth ranks, repeat these controls including removal of role methods on all 180, the 41 primary reports, reports with no directly matched target, the full-budget primary subset and the primary subset excluding Falcon. Keep the primary registered experiment unchanged. No pooling with the ninth benchmark.

```sh
python3 -B chance.py
python3 -B chance.py --tenth
python3 -Bm unittest test_quality
```

## Tenth results

[Per-case results](results/tenth/chance.csv) · [Paired checks](results/tenth/chance-summary.csv)

On the 41 primary reports a random ten gives 0.593 expected hits. Drawing from matched files gives 1.092. Sampling within the files selected by the graph gives 1.027. The graph alone gives 1.167. The paired project sign test for graph versus selected files gives p = 1. Removing role methods raises the distance result to 2.472 on these hard inputs.

On all 180 reports, distance gives 72.16 compared with 70.27 for just the matched logging and stack methods (project p = 0.125). Removing the matched methods gives 13.96. In the 107 reports with no directly matched target the graph gives 1.56, versus 3.22 resampling within its chosen files and 4.04 drawing from matched files. The within-file advantage in this subset is not established in either wave. Direct evidence explains much of the apparent standalone effect. An operational test must include a prospective decision about when to trust these initial methods.
