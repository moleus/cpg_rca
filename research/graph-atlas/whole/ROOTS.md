# When the winning route starts at a message absent from the ticket

LENS-342 is the sole Top-10 gain of the primary combined transfer rule. After seeing this result, inspect its route and rerun the same rule with narrower roots. Keep the prior, graph, roles, classpath, labels, production rule, candidate set and ties fixed. The previous observations experiment narrowed roots for the distance score, with all matches and a separate unique frame matcher. This follow-up holds the original cap fixed, including for the combined rule.

For each of 215 pre-fix graphs use the same six logger and ten stack method matches at most. Supply the available frame triples to mark exact sites inside those original methods. Compare four searches. The original uses logger calls and all calls or throws in the matching stack methods. The second keeps just the logger calls. The third keeps just calls or throws in stack methods. The fourth keeps the logger calls and eligible expression nodes on indicated frame lines in those methods. Include unmatched or ambiguous frames as produced by this stem and method matcher. Do not equate exact line numbers with true execution. Require graph identity, receiver and values distances, and all three original transfer flags to agree for each declaration before scoring the variants. Inspect whether the original shortest values witness for a target starts at a matched logger call or elsewhere in a matched frame method. A matched logger method can contain multiple calls and an observed frame can be stale. Label these origins as source candidates only.

Report the 32 primary cases separately. This diagnostic is prompted by the observed LENS-342 gain. It cannot provide independent confirmation of a new scoring rule.

## The apparent LENS-342 win

At the pinned [parent](https://github.com/apache/lens/tree/4a5c02a02ae85ecab7d52d9f59c6238923d41593) the path follows a boolean literal in [JoinResolver at line 1016](https://github.com/apache/lens/blob/4a5c02a02ae85ecab7d52d9f59c6238923d41593/lens-cube/src/main/java/org/apache/lens/cube/parse/JoinResolver.java#L1014-L1018), a parameter and [field assignment](https://github.com/apache/lens/blob/4a5c02a02ae85ecab7d52d9f59c6238923d41593/lens-cube/src/main/java/org/apache/lens/cube/parse/CubeQueryContext.java#L325-L347), then a field read, negation, conjunction and branch guarding an [info call at line 475](https://github.com/apache/lens/blob/4a5c02a02ae85ecab7d52d9f59c6238923d41593/lens-cube/src/main/java/org/apache/lens/cube/parse/CandidateTableResolver.java#L454-L476). A true flag on the same object would actually suppress this log until the state changes. The compiler tracks possible influence, not the sign of that influence.

In the frozen description there is one NullPointerException, with the [stack frame at line 459](https://github.com/apache/lens/blob/4a5c02a02ae85ecab7d52d9f59c6238923d41593/lens-cube/src/main/java/org/apache/lens/cube/parse/CandidateTableResolver.java#L459). Neither a frame at 475 nor either of the two distinctive message fragments at that site occurs in the description. There is no evidence that the earlier exception and the later log happened on the same invocation. The [patch](https://github.com/apache/lens/commit/f57a9a149f0e670f47b586080f14113ccd533ed8) inserts a check after old line 1084. The successful graph witness starts from a different expression inside the right method. The method is a true positive under the benchmark label.

With the original budget, full stack methods plus log roots or stack methods alone move LENS-342 from 13 to 1 under the combined rule. Log roots alone give 13. Log roots with frame-line expressions give 14. For ZEPPELIN-2988 the same four treatments give 80, 9, 80 and 80 against the initial 9. None of its three targets received a bonus. Higher-scoring competing methods explain the drop.

## Replay

From whole, build an isolated observer into a fresh BUDGET directory. Return to graph-atlas to run the original Worker with that classpath. The observer executes only after the main projection, and resets the visited counters before the graph is finalized. Omit --work on the last line to recheck the published evidence without a compiler.

```sh
RUN="$BUDGET" sh root-build.sh
cd ..
WHOLE_CLASSES="$BUDGET/classes" ROOT_BUDGET=1 PYTHONPATH="$PWD:$PYTHONPATH" python3 -B whole/factor_graph.py "$W"
cd whole
python3 -B root_budget.py --work "$W"
```

## Results for four policies

[Independent observer](RootBudget.java) · [Graph identities](results/ninth/budget-build.csv) · [Ranks](results/ninth/budget-ranks.csv) · [Summary](results/ninth/budget-summary.csv) · [Target origins](results/ninth/budget-witnesses.csv) · [Compressed projections](results/ninth/budget-paths.tsv.gz)

All 215 graph identities and original distances agree, yielding 860 paired searches. In the 32 primary reports the starting score gives 11 Top-10 hits. Keep both caps fixed in every row. The reached column counts reports with a reached edit method via receiver-augmented traversal.

| Search roots | Reached | Value routes to target methods | Combined Top-10 | Distance Top-10 |
|---|---:|---:|---:|---:|
| Original |14|21|11|12|
| Logger methods |5|4|10|11|
| Stack methods |10|18|12|12|
| Logger methods and exact frame expressions |10|16|10|11|

Of 21 shortest values witnesses, 12 begin outside matched logger calls and outside indicated frame lines. There are three matched log origins and six origins on the indicated lines. In the whole intake, 169 of 253 witnesses lack either kind of direct support. A witness represents one selected shortest path per target method. A longer supported route might coexist with it. Logger and frame indicators can overlap. A frame method may be empty of candidate expressions. Reaching a method with no expression at a positive distance never counts as a hit on this measure.

## A false constant in the historical rule

The independent node-kind check initially disagreed for method 3547 in DELTASPIKE-618. The frozen [Perl rule](../atlas/project_rank.pl) and [Python reproduction](ninth_replay.py) search a formatted point including its path for /literal/. A package with this name makes the read of customDefaultFolderNameBuilderClassName in FolderLiteral.java at line 55 look like a literal. For the original policy four candidate bonuses across DELTASPIKE-618 and DELTASPIKE-656 are spurious. Neither case belongs to the hard 32. The original implementation is retained for comparability. The separate typed_combined column uses operation and name fields directly. All 215 original target ranks are unchanged with that fix. The restricted policies also retain identical Top-10 totals. The distance rule never checks literal flags.
