# Sensitivity of the ninth graphs to the observed roots

Keep the original graph and prior fixed. The prior has access to historical features and observations. Removing an observation from the traversal alone does not remove its influence on that prior. These diagnostics measure the marginal contribution to graph search. They do not measure event loss rates or rerun the full information pipeline. No results of the ninth full-graph ranking have been read when specifying these contrasts. Intake, label coverage of the old candidate pool, old ranks and independent chronology checks are known.

On the same union of declarations and prior candidates as the prospective score, apply the preregistered distance increment for positive distances through 24 hops with worst ties. Compare the following changes to the all-roots traversal, with the original traversal and the unchanged initializer as references.

* Use only logging roots, only method-level stack roots, the first matched anchor of each type, or both lists without truncation. First means the matcher's order, which can differ from execution order. Each stack method supplies all calls and throws. The expression chosen by a logger match can be ambiguous as well.
* Restrict the stack contribution to observed file stem, method name and line with a single enclosing method, as implemented by Extra. Compare with the same unique match expanded to all invocations in that method. Include logger roots in both.
* On the 35 reports with shifts previously documented in VERSIONS, replace each of the 74 frame locations with its uniquely recovered textual counterpart. Compare against the original exact-line experiment. Use the same Git parent and all logger roots, without changing method-level stack input. Require identical graph digest and method inventory and identical receiver distances. Keep literal duplicate collapses and ambiguities. Report the other 180 cases as unchanged. The earlier first-parent source is a proxy for the running release. A relocated line need not be correct.

Evaluate positive-distance coverage per report, number of reached declarations and Top-10. Count cases in both directions. Report all 215 and the primary 32. For relocation also report the affected subset. Paired project sign flips and project bootstrap ranges describe uncertainty as in INFERENCE. Small samples and repeated analyses are exploratory. Keep these experiments separate from the primary comparison. Diff labels, the earlier patch reviews, and target methods must never enter traversal or relocation.

Run the first command in the atlas directory after both ninth_graph jobs, using the same RUN and W. The script reads only the observation cache, Git census, sources and alignment projections. Then use the paired methods table produced by ninth_replay for scoring. Omit --work on the last line to verify offline.

```sh
PYTHONPATH="$PWD:$PYTHONPATH" python3 -B whole/moved.py "$W" whole/results/ninth
cd whole
python3 -B observations.py --work "$W"
```

## Results

[Build check](results/ninth/observations-build.csv) · [Additional distances](results/ninth/observations.tsv.gz) · [Per-report ranks](results/ninth/observations-ranks.csv) · [Totals](results/ninth/observations-summary.csv) · [Paired uncertainty](results/ninth/observations-diff.csv)

All 2,150 report by treatment rankings passed the check against the paired candidate table. In the 32 primary reports the initializer scores 11/32. The rankings below always use the distance bonus, distinct from the primary combined transfer rule.

| Roots | Reached methods | Reports reached | Top-10 |
|---|---:|---:|---:|
| Original cap |18,154|14|12|
| Both lists uncapped |19,539|14|12|
| Only logging |9,931|5|11|
| Only stack methods |12,154|10|12|
| First log and first stack method |9,882|8|12|
| Logging with uniquely mapped frame methods |18,687|14|12|
| Logging with unique exact frame lines |13,600|11|11|
| Logging with content-relocated frame lines |14,157|12|11|

Removing stacks at the graph input loses nine reachable reports, with no gains. They are concentrated in three of six projects. A naive paired sign test over reports gives 0.00391. Flipping projects gives p = 0.25. Truncation to just the first of each loses six reachable reports but leaves the Top-10 count unchanged. Full method lists expand the traversal beyond the original cap without improving primary coverage.

## What correcting the source line actually recovered

On the 35 reports with relocated frames the second build used all 74 proposed moves. All underlying graph identities and general receiver distances matched. The number of unique frame matches by the compiler goes from 217 to 242, and matched method and line pairs with an eligible expression from 177 to 212. For 34 reports at least one exact-line distance changes. The traversal gains 2,143 methods and loses 232. It reaches a fix in 28 instead of 23 reports, with five gains across three projects and zero losses. The report-level two-sided p is 0.0625 and the project sign flip gives 0.25. This warrants replication with known executable revisions.

| Newly reachable report | Previous rank | After relocation |
|---|---:|---:|
| LENS-179 |4|4|
| LENS-575 |5,283|104|
| NUTCH-1647 |2,316|71|
| ZEPPELIN-1843 |7,053|350|
| ZEPPELIN-286 |2|2|

The first and last were already in the Top-10. The other three remain outside it. Across all 215 inputs there are now 126 reports with a path instead of 121, with the same 38 Top-10 hits. Apparent line alignment matters for the search space. No improvement in the hit count is demonstrated by this particular repair.
