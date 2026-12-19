# Do the locations of the observed events matter?

This follow-up is exploratory. The earlier metrics are known. Compare receiver reachability at 24 steps on the full Java scope in the 28 eighth reports with two artificial observation sets. Preserve the number of unique roots, the historical production indicator, and the operation kind of each root. Log-like calls retain their lower-case method name. All other calls and throws have separate classes.

* Global randomization samples without replacement across the source tree within those classes.
* Local randomization additionally preserves the exact file of each root. A file with few logging calls can force original roots to remain. Measure retained roots and how often the full set stays unchanged.

Generate 199 draws per setting and issue with a deterministic seed, without reading any evaluation labels or ranking. Original nodes are eligible in both controls. Match the baseline graph digest and all its receiver distances. Keep the initialized ranking unchanged and evaluate the same positive-distance bonus. Publish draw-level numerical results, overlap, reached methods, reached targets, target rank and Top-10. Compare coverage of true fixes to total coverage and report the empirical spread of aggregate counts. No exchangeability assumption is justified across all call sites. These simulations are diagnostic controls, not confirmatory p-values. They do not measure text search quality or the chance an exporter drops a line. Nonproduction and artificial calls remain possible in the all-source graph.

After the 15 Sqoop runs, global randomization reached more targets and a much larger candidate set. Add an exploratory distance-only comparison inside the same frozen candidate pool. Check budgets of 10 and 100. In the first distance band containing a fix, publish the number of earlier candidates, the size of the tie and how many methods in the tie are targets. Use both the worst tied rank and the exact chance of including a target with a uniform order inside the tie. Do not fill the budget with unreachable methods. Scores for the main analysis stay unchanged.

Compile with build.sh. Set WHOLE_PLACEBO=1 only for this run and use a separate output directory named placebo. Run placebo.py with NumPy after the 28 replays and use verify_placebo.py without any dependencies to recheck the published records and summaries. The script tests real ranks and graph digests against new-ranks and new-build. All reachable method IDs are retained internally as a distance vector indexed by draw. The public table retains counts, ranks and ties per draw. One draw uses the original anchors and 398 use the randomized locations. The local draws reuse a partial Fisher-Yates shuffle within each stratum. Both settings sample independently from uniform permutations and permit overlap with real roots. The compiler only receives the observed source roots. The seed uses their ordered lists.

## Eighth reports

[Per-draw audit](results/new-placebo.tsv.gz) · [Seeds and forced matches](results/new-placebo.csv) · [Aggregate statistics](results/new-placebo-summary.csv)

| Summed across 28 reports | Observed | Same file mean | Same project mean |
|---|---:|---:|---:|
| Original roots retained | 1,738 | 668.92 | 20.54 |
| Reports with unchanged root set | 28 | 7.11 | 0.11 |
| Reachable candidates | 4,965 | 7,151.83 | 8,910.90 |
| Reports with reachable fix | 9 | 8.43 | 11.69 |
| Reports with eligible reachable fix | 9 | 8.42 | 9.63 |
| Initialized plus distance, Top-10 | 8 | 8.00 | 7.63 |
| Distance only, worst-tie Top-10 | 0 | 0.04 | 0.55 |
| Distance only, uniform ties Top-10 | 1.50 | 0.11 | 1.06 |
| Distance only, uniform ties Top-100 | 4.00 | 4.36 | 4.36 |

In all 199 same-file draws the same eight reports remain in the Top-10 after applying the bonus. The project-wide draws affect only SQOOP-2349 and SQOOP-505. The project-wide control reaches more methods and often more fixes, which makes the raw count of reachable labels a poor quality measure in isolation.

The exploratory distance-only budget of ten with uniform ties is sensitive to two reports. In SQOOP-2349 one of the first twelve tied methods is correct. In CAY-2318 one correct target ties with two other methods after eight earlier ones. Their expected hit contributions are 10/12 and 2/3. None of the 199 local draws and 46 of 199 global draws reach this aggregate. The effect disappears with worst ties or at a budget of 100. Operation and root count matching do not balance every property of a method or its connectivity. The 28 reports are the units under study, not 11,172 independent observations.
