# Can we distinguish a useful path from a large connected region?

This secondary experiment is specified before examining ninth ranks. The [primary combined-rule evaluation](ninth-project.md) remains unchanged. The eighth ranks are known. Any improvement on those 28 reports is developmental.

A backward search from a consumer may lead to one writer, hundreds of getters or none of the relevant sources. A path into a method competes with every other method reached by the same observation. This experiment measures the selectivity of each route and compares two rankers with identical inputs except for the traversal features. All explicit declarations and any unmatched prior methods compete even if no route exists.

* The common features include the initialized score, its worst-tie rank and relative magnitude, pool membership, production indicator, method size, constructor and action-name indicators, file-level evidence, expression and invocation counts and observed roles. This control already includes graph-derived prior evidence.
* The additional features cover values, receivers, broad roots, log-only roots and three call directions. They measure reachability, distance, worst-tie distance rank, the fraction of declarations reached and concentration within a file. The exact-line channel is excluded because earlier training cases lack it.
* The learner sees no repository, file name, raw method name, project-specific identifier, target count or patch text. Sample weights total one across all represented positives per training case, five across negative methods ranked in the first hundred by the prior and two across up to 300 uniformly sampled remaining negatives. No sampling occurs in evaluation. Unrepresented training cases contribute no training rows. Report them. Training uses 70 histogram boosting iterations, at most six leaves, a learning rate of 0.075, regularization of two and deterministic seeds. Outputs are ranking scores. They are unsuitable as absolute probabilities.
* Compare the prior to each model and to equal-weight reciprocal-rank fusion with the prior. In each fusion sum one over ten plus the worst position for each component. The contrast of interest is fusion with paths versus fusion without the extra paths. Also report gains and losses against the prior, including per repository. The main question is whether the paths improve a matched control.

Train on the 313 historical cases to evaluate the 28 development cases. For the separate ninth diagnostic include all 341 historical cases in training and use the prior-root graph. The original base models are unchanged. Require exact identity of the expanded prior ranks, target mapping and pool sizes with the independent Perl evaluator. Report all 215 cases with the same primary, unique and outside-frame-file eligibility as the [prospective protocol](ninth-inputs.md). No score on the ninth set may select the primary model.

## Reproduce

Use the [cloud workspace](whole/README.md) with one BLAS thread, the completed full-source builds and the prior replay. The code accepts the compact method projections from whole/results or the matching raw streams under RUN/main and RUN/repaired. It checks every method count and graph identity against the published build tables. W/prospective stores the per-report ranks. The ninth command additionally requires the complete prior audit.

```sh
python3 -Bm atlas.test_full_rank "$W" &&
python3 -Bm atlas.full_rank "$W" development &&
python3 -Bm atlas.full_rank "$W" ninth
```

For an offline historical replay, unpack the verified [project bundles](whole/results/past-methods) under RUN/historical-methods. The archived replay needs all 313 entries and the completed past build, rank, feature and target tables. Partial releases are checkpoints. The batch command checks the uncompressed projections against the bundle inventory and the compiler table before scoring.

```sh
(cd whole && python3 -B pack.py --unpack "$RUN/historical-methods") &&
perl atlas/project_batch.pl "$RUN/historical-methods" whole/results/past "$RUN" whole/results/past-methods/inventory.csv > "$RUN/past-ranking.csv"
```

[Implementation](atlas/full_rank.py) · [Control tests](atlas/test_full_rank.py) · [All-method prior and store controls](project-ranking.md) · [Additional graph relations](project-overlay.md)
