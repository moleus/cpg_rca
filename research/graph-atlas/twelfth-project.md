# Ranking by symptom words absent from the observed methods

**Predeclared decision.** Use the [new Apache intake](twelfth-inputs.md) and report the joint method below against the unchanged initialized prior. The earlier 118 reports are development controls. Never pool them with the new test to decide whether it met the target. Report all four variants, paired gains and losses and the sensitivity groups in the intake. Method ties use the worst position. Zero means no identified target. Each primary issue contributes at most one hit.

## Why look beyond the stack?

In the [eleventh evaluation](eleventh-results.md), test calls selected no changed methods. [Name matching](project-slots.md) gave a gain on a method with no frame. A large part of each log is a literal format string or repeated class name that points back to the same logger. Terms absent from the observed methods might describe an operation, a configuration key or a value supplied by an earlier call. The [ranker](atlas/residual.py) discounts terms already accounted for by the logger or stack methods. It keeps both the source and the baseline even in the absence of a path.

## Fixed scores

1. Use the existing recognized log lines and qualified exception headers at weight 1. Include Java source frames starting on their own line at weight 0.4. Use the maximum per token. Keep identifiers and their components from the [previous tokenizer](atlas/witness.py). Exclude the title, free-form explanation, patch, new tests and other reports.
2. Verify the pinned tree and all Java blobs. For each unambiguous production declaration, take its full pre-fix lines including any comments and string literals. Include its method name and file stem. Count each term once per method. Skip terms occurring in over one fifth of these methods. Require at least two matching terms. Correlated components can match a single identifier.
3. For each matched term multiply query weight by log((1 + methods) / (1 + occurrences)). The source multiplier starts at one, adds one for presence in the file stem or method name and adds half for presence in a quoted string. Divide the sum by the square root of one plus the number of distinct body terms divided by 60. This is the plain variant. Exclude methods with any observed role from the new bonus only.
4. For the residual variant, multiply each contribution by 0.25 if the term appears in **any** observed method, its name or its file stem in the expanded view. This is a lexical approximation. A value may be computed inside the observed method even if it is absent from the text.
5. The primary joint variant multiplies the residual score by one plus 0.35 for an exact-root path and 0.25 for an unrestricted value path. These are separate positive-distance checks. The rotated control shifts residual scores one eligible declaration per file in lexical method-key order before applying the recipient's path factors. Singletons are unchanged.
6. Compute the worst tied position separately for the prior and each positive signal. Sum 1 / (12 + prior position) and 0.85 / (12 + signal position), using zero for an absent signal. All baseline candidates and source methods compete. Use no top-file cutoff or training on the new projects. The choice of weights is a hypothesis, with no empirical guarantee.

## What to check in the cloud

After both complete graphs and the paired projection in whole/results/WAVE, use the same lab environment and W as the [intake replay](twelfth-inputs.md). The [checks](atlas/test_residual.py) cover tied ranks, input exclusions, overlapping terms, multiple roles, unknown prior entries, collisions, empty evidence and invalid spans. The main routine requires the exact pool, declared count, source manifest, mapped target count and initialized rank for every primary issue. If a check fails, retain the failure and repair the reader before interpreting comparisons.

```sh
python3 -Bm atlas.test_residual
for wave in ninth tenth eleventh twelfth
do
  ATLAS_INTAKE="$wave" python3 -Bm atlas.residual "$W" || exit 1
done
```

Per wave the output is residual.csv and residual-links.tsv. The link ledger includes eligible matches in the top ten by evidence or fused rank, plus every matched target. Report how many targets have evidence before fusion. Inspect whether a gain also occurs in the plain, residual or rotated control before attributing it to a data path.
