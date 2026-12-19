# Which relations account for the traversals?

The ordinary search can use both guards and values. Its name alone does not distinguish them. Use the same prior roots, 24 hops, immutable pre-fix graphs and all-method prior as in the ninth primary comparison. Keep the 32 primary reports as the first analysis. Also run the same code on the remaining 183 and report the 215 together. These are exploratory checks. This plan follows known history, probes, prior eligibility, input quality and manual reviews. The prospective full-graph outcomes are still unseen.

Hold local expression links fixed. Toggle all 16 subsets of four families. Bit 1 enables argument, return and yield. Bit 2 enables field loads and stores. Bit 4 enables condition and control. Bit 8 enables resolved and unresolved receiver links. Never enable voidReceiver or indexedBuffer. The mask 15 must reproduce the receiver distances and mask 7 the values distances of every original declaration, including unobserved ones. For each family compare the full graph with the graph omitting just that family. Count both necessary and sufficient evidence relative to the local links. Use the average marginal contribution over all 24 family insertion orders to decompose changes in reached methods, reports with a path, and Top-10 hits for the fixed distance bonus. Positive shifts in reach need not improve ranks.

Run two additional diagnostic controls per report, 99 draws per control with a deterministic seed independent of the labels. Keep all nodes, roots, scores and method sets. Shuffle producer ends of argument, return, load and store links separately. Keep the producer and consumer operation kinds and degrees per relation. In the first control also preserve the producer and consumer file pair, in the second preserve only their production flags. Leave all other edges untouched. Count edge slots with changed producer IDs. A repeated producer may remain in place. The permutations may generate parallel edges, impossible paths or loops. These are artificial controls measuring sensitivity to correspondence, not samples of possible programs or tests of statistical significance.

For a fixed review budget, also compare the graph alone. Review only reached methods. Order by distance. Report both the pessimistic tie rank and exact expected successes for a uniform permutation within the first tie containing a target. Compare with ten uniform choices from the full union without replacement. Keep the observed prior and a distance bonus evaluation separate. Do not equate any of these results to live log availability or to the chance of identifying one service in a small set. Retain all reports, missing roots, ties and methods that have no initial score. No changed line, target ID or outcome is passed to the JVM.

## Replay

Compile the isolated observer into a fresh directory, e.g. set FACTOR to a new absolute scratch path. Use the same W and RUN as the ninth graph run. Neither the baseline source nor its JVM classes are modified. A separate compilation inserts one observer after the original searches and before writing final counters. Run the tests and the replay from graph-atlas. Case IDs are optional priority requests. The runner always processes every intake case.

```sh
RUN="$FACTOR" sh whole/factor-build.sh
(cd whole && WHOLE_CLASSES="$FACTOR/classes" python3 -Bm unittest test_factor)
WHOLE_CLASSES="$FACTOR/classes" PYTHONPATH="$PWD:$PYTHONPATH" python3 -B whole/factor_graph.py "$W"
cd whole
python3 -B factor.py --work "$W"
```

For offline verification use factor.py without --work. NumPy is required. Each K record identifies the next case, I gives the column, changed producer count, visited nodes and reached declarations. J gives the first permutation column, eligible edge slots, potentially movable slots, root count and seed. Each U row has a one-based declaration ID and 214 unsigned bytes as hex. The first 16 are masks 0 through 15, followed by 99 file-pair shuffles and 99 project shuffles. Zero means no positive distance through 24 hops. Omitted declarations have only zeros. D is the original graph digest. The raw_sha256 value in the build index covers all bytes between K records excluding the K header. Shuffles cannot affect compiler attribution or the preceding primary analysis.

## Results on 215 reports

[16 combinations](results/ninth/factor-summary.csv) · [Contributions](results/ninth/factor-families.csv) · [Shuffled edges](results/ninth/factor-shuffles.csv) · [Per-report scores](results/ninth/factor-ranks.tsv.gz) · [Method distances](results/ninth/factor-projections.tsv.xz) · [Graph identities](results/ninth/factor-build.csv)

There are 46,010 report and search combinations including the original. Every base receiver and values distance matches the archived original. The primary set has 32 reports with 212 targets. Top-10 uses the initial ranking with a distance increment in the last column. The third column counts reports with any positive-distance path.

| Mask and intervention | Reached methods | Reports reached | Top-10 |
|---|---:|---:|---:|
| 15, original |18,154|14|12|
| 14, no parameter or return links |345|1|11|
| 13, no fields |8,038|7|11|
| 11, no guards |15,617|12|11|
| 7, no receivers |10,489|11|12|
| 0, local |178|0|11|

Averaged over the 24 orders, adding argument and return links contributes 8.5 reports with a path, fields 3.5, guards 0.67 and receivers 1.33. Several can be necessary at once. The sole extra hit is LENS-342, whose path requires calls, fields and guards. See the [observation caveat](ROOTS.md). With no distance prior, ranking by path length alone and resolving ties uniformly gives 2.606 expected hits on 32. Worst ties give two and ten uniform choices per expanded pool give 0.331. Only four reports contribute to 2.606. ODE-176 and ZEPPELIN-2515 each contribute one, LENS-92 contributes 2/7 and ODE-194 contributes 0.321.

On each of 99 draws, the file-pair control changes about 933,206 of 1,355,346 eligible edge slots. It reaches 14.75 reports on average, with 1.892 expected distance-only Top-10 hits and 11.27 with the prior. Across-project-file shuffling within each repository reaches 21.19 reports and gives 0.304 distance-only and 11.71 with the prior. More paths can make a short review list less useful. No exchangeability claim applies to this diagnostic. On all 215 inputs the local-only graph already gives 105.07 expected hits. The full graph gives 112.24. Direct evidence in this easier population is a major difference.
