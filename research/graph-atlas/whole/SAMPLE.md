# Project-balanced diagnostic sample

The all-source comparison covers all 313 earlier reports. To repeat the more expensive depth, call-matching and randomized-observation checks on different code, also take up to three reports per earlier repository in increasing SHA-256 order with the prefix defined in sample.py. The prefix was fixed before measuring the additional traversals on these projects. We considered sample sizes using the number of cases and Java files, then chose 89 cases, 34 projects and 169,972 Java files to fit the compute and disk budgets. Selection does not depend on graph success or the results of a fix. The base performance is already partly known. These are exploratory checks. Retain all selected cases and report failed builds.

The earlier reports lack the eighth line projection. Exclude exact-line variants from interpretation. Do not mix the 89 with the 28 or count them twice in the 313. Local root shuffles can be nearly deterministic. Use both same-file and project-wide controls, including fixed review budgets. Reuse 24 expression steps, the same prior and ties, 199 draws per setting, and the original 500,000-state limit for matched calls. State limits do not apply to ordinary unbounded breadth-first traversal.

Run the full primary replay first. For the selected cases request only all Java. On a fresh class directory built by build.sh run the following from whole. A failed JVM leaves already completed reports intact. Use a larger heap and the same output directory to retry any failures.

```sh
export WHOLE_PLACEBO=1
python3 -B run.py --detail --extra --scopes all --cohort past --out sample --rescue --issues TIKA-4739
python3 -B run.py --detail --extra --scopes all --cohort past --out sample --issues $(python3 -B sample.py | tr ' ' '\n' | grep -v '^TIKA-4739$')
```

After scoring all 313 with the matched API pins, retain the original past tables and run the secondary comparison in its own files. To replay the two audits offline, start at pack.py with RUN set to a fresh writable directory. The inventory must cover the selected cases.

```sh
python3 -B extra_score.py --sample
python3 -B placebo.py --sample
python3 -B pack.py --unpack "$RUN/historical-methods"
python3 -B verify_extra.py --sample --methods "$RUN/historical-methods"
python3 -B verify_placebo.py --sample
```

## Results of the 89 replays

All [89 complete source graphs](results/sample-extra-build.csv) reproduced their original graph digests. The additional visitor counts 81,250,647 syntax occurrences, 169,972 file roots and 8,432,244 syntax sites. Of 12,591 sites absent from the value traversal, eight resolve to explicit source methods, 11 to other executable elements and 12,572 remain unknown. TAJO-1056 hit the separate limit of 500,000 matched-call states. Its truncated result stays in the denominator. The unbounded receiver traversal has no such limit.

| Intervention | Reached methods | Reports with reachable fix | Top-10 |
|---|---:|---:|---:|
| Log roots only |42,776|18|24|
| Stack roots only |135,922|28|24|
| First method of each kind |87,113|27|25|
| All prior roots with receivers |160,504|39|24|
| Keep production nodes only |106,441|39|24|
| Match calls and returns |82,988|28|24|
| No depth limit |390,858|53|24|
| Calls in both directions |1,062,692|82|23|

[Search comparisons](results/sample-extra-summary.csv) · [Per-report ranks](results/sample-extra-ranks.csv) · [Randomized roots](results/sample-placebo-summary.csv) · [Draws](results/sample-placebo.tsv.gz)

The initializer and receiver bonus both have 24 hits, trading one gain for one loss. Real observations reach fewer methods and fewer fixes than same-file replacements on average. Same-file shuffling yields 43.78 reachable reports and 24.35 Top-10 hits on average. 198 of the 199 draws reach or exceed 24 hits. With no prior and uniform tie breaking the expected Top-10 count from distance alone is 7.42. Replacements anywhere in the same project yield 2.53 and those in the same file yield 8.14. For a budget of 100 real observations yield 19.39 against 22.45 in the same-file control. Broad project permutations miss important file-level information. Actual and synthetic roots may overlap. The draws do not constitute independent new incidents.

## Next check

After seeing the ninth primary Top-10 counts but before reading any randomized-root results there, repeat the seeded Placebo.java control on those 215 graphs with the original restricted roots. Compare the same 32 primary reports and all 215. Retain all declarations and unmatched candidates in that experiment, including the zero-prior tie. The prior has access to observations. Compare graph-only distance at a budget of ten separately. Keep the 199 in-file and 199 global draws including coincidences, as well as root-free cases. These comparisons are exploratory.

## Root controls on the prospective cases

[Control table](results/ninth/root-summary.csv) · [Per-report ranks](results/ninth/root-ranks.tsv.gz) · [Projection inventory](results/ninth/roots/inventory.csv) · [Matched comparisons](results/ninth/matched-sensitivity.csv) · [Influence](results/ninth/matched-influence.csv)

Checked 85,785 report and search combinations including the originals, across the same expanded pools as [the edge study](EDGE.md). In the 32 primary reports the 2,583 original roots lead to 14 reachable reports, 2.606 expected hits with distance alone and uniform ties, and 12 hits with the prior. Same-file shuffling retains 1,001 roots on average and gives 16.67 reachable reports, 2.431 expected distance-only hits and 10.95 prior-assisted hits. 106 of 199 draws reach or exceed the original distance-only total and 13 reach or exceed the prior-assisted total. Whole-project replacements retain 41.6 roots on average and yield 14.37 reachable reports, 1.387 expected hits and 11.78 with the prior.

The two original analyses of the 215 cases agree on every common numeric field. Most of the primary distance-only difference against shuffled edges within file pairs disappears upon removing ZEPPELIN-2515, from 0.715 to 0.100 expected hits. Against shuffled roots within the same file the difference of 0.175 becomes −0.223 on removal of that case. These sensitivities were chosen after inspecting the outcomes. On the full 215, same-file randomization reduces distance-only expected hits from 112.24 to 58.43. Cases directly represented in the evidence drive a very different result than the off-stack subset.

From graph-atlas use the same class directory as the original ninth graph run. Supply ROOT_PARTS and zero-based ROOT_PART only to partition a run across independent workers. Omit --work on the random_roots command for offline verification. K identifies a case, Q the draw, roots, retained roots, visited nodes and methods. Y contains the Base64 encoded array of 399 distances for a declaration. Zero denotes no positive route and missing declarations have all zeros. The first column is original, the next 199 are project controls, the last 199 are file controls. D identifies the initial graph.

```sh
WHOLE_CLASSES="$RUN/classes" WHOLE_PLACEBO=1 PYTHONPATH="$PWD:$PYTHONPATH" python3 -B whole/factor_graph.py "$W"
cd whole
python3 -B random_roots.py --work "$W"
python3 -B sensitivity.py
```
