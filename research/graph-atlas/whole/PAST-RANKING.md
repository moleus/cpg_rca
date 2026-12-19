# Historical rankings on the expanded method pool

[Original Perl run](results/past-ranking.csv) · [Independent replay](results/past-typed.csv) · [Disagreements](results/past-literal-disagreements.csv) · [Paired checks](results/past-ranking-summary.csv)

The [previous analysis](HISTORICAL.md) compared scopes while keeping the old candidate list. Here the [batch ranker](../atlas/project_batch.pl) checks each compressed projection against the declared Git parent, method and path counts and SHA-256 of the decompressed data. It evaluates all 6,223,720 explicit methods from 313 parents across 34 projects and retains five unmatched original rows. The original candidate lists total 464,938 rows. These totals count reports separately. The independent [Python checker](past_literal.py) recomputes all six frozen rankings, using the same positive-distance rule, exact target identities and worst ties. Every field of the original 313 rows matches.

| Rule | Hits in first ten | Gains | Losses | Project sign p |
|---|---:|---:|---:|---:|
| Initialized |92|0|0|1|
| Distance |89|1|4|0.375|
| Stored |85|11|18|0.214|
| Supplied |84|12|20|0.192|
| Constant |72|5|25|0.0021|
| Combined |79|5|18|0.0199|

The historical cases have been used for development. The paired diagnostics are exploratory. Candidate expansion changes the comparison relative to a fixed pool. This dataset offers no support for unconditionally increasing the weight of literal arguments.

## Literal package control

The old matcher searches the entire serialized point for a literal segment. The control explicitly separates the operation and name after the Java source path and line. Keep the uppercase read heuristic unchanged. It is still a lexical proxy for a constant. The validator asserts that every disagreement is explained by the path.

Across 19 IoTDB reports, 44 eligible candidates receive an undeserved bonus. The operations are 24 reads and 20 calls. The original 24,686 bonuses drop to 24,642. Best-target ranks change in 18 reports for the constant rule and 11 for the combined rule. No Top-10 decision changes. For IOTDB-3340 the constant rank moves from 64 to 63 and the combined rank remains 11. The two sets of columns stay separate to preserve historical results.

## Reproduction

The cloud cache already held all 313 methods files. Both runs verified their complete contents against the inventory. On a fresh machine unpack them from the archive. Run the following in graph-atlas with a fresh RUN directory.

```sh
export RUN
(cd whole && python3 -B pack.py --unpack "$RUN/historical-methods")
perl atlas/project_batch.pl "$RUN/historical-methods" whole/results/past "$RUN" whole/results/past-methods/inventory.csv > "$RUN/past-ranking.csv"
cd whole
python3 -B past_literal.py --methods "$RUN/historical-methods" --out "$RUN"
python3 -B past_literal.py --out "$RUN"
```

Without any new computation of the graphs or decompression of the packs, python3 -B past_literal.py rechecks agreement and paired summaries under whole/results.
