# How much can changing the starting nodes recover?

On the [line transfer inputs](whole/LINE-TRANSFER.md), **changing the starting nodes opens four more opportunities** beyond the archived prior and unrestricted receiver traversal. Only one comes from raw exact frame lines. None of these counts measures a new ranker. This is a retrospective limit on positive bonuses with an unchanged base ranking.

[Per-report ledger](results/line-ceiling-cases.csv) · [Stage totals](results/line-ceiling.csv) · [Rebuild](atlas/line_ceiling.pl)

## Which methods survive?

These are the 228 previously assessed difficult cases and the ten development cases from intake 17. Keep them separate for performance comparisons. Of the 228, 157 have no [archive overlap](archive-overlap.md) even at project level. Prior experiments have already seen these reports. The panel omits earlier unassessed cases by construction.

| Audited stage | Method labels | Reports retaining at least one |
|---|---:|---:|
| Original retrieval | 671 | 204 |
| Full pre-fix declarations | 1,051 | 238 |
| With expression | 1,043 | 238 |
| Uniquely mapped in full candidate list | 1,051 | 238 |
| Earlier score and positive receiver path within 24 edges | 166 | 91 |

The full inventory includes 312,453 regular Java paths and 3,243,863 method declarations counted across snapshots. The candidate lists retain another 59 unmatched records. All 306,806 earlier candidate positions plus 2,937,116 additions are accounted for. The hard gate loses 35 prior hits and gains eight, leaving 40 hits out of 238. Use this gate only as a control.

The graph inventories list 3,367,207 local declarations, 3,075,153 parameters, 816,687 instance fields and 547,896 static fields. They also list 642,347 unbound accesses. Of 16,978,823 explicit calls, the visitors classified 7,988,475 as source calls, 4,410,752 as other resolved calls and 4,520,488 as uncertain. They missed 59,108 sites, including 57,564 in intake 11. These are [historical visitor versions](wave-funnel.md). Intakes 15 through 17 record zero missed sites. The [initializer repair](whole/COVERAGE.md) was tested on a separate panel. A parsed file gives no guarantee that the compiler could resolve a call or connect a write to its read.

## Limits on a positive bonus

A target outside the top ten cannot displace a higher or tied candidate when the target's score stays fixed and competitors can only receive nonnegative increments. Count a report once if it already hits under the archived initialization or if **any** edited method qualifies for a bonus. Give the oracle every such case, regardless of ties, false leads or production restrictions. Each row extends the previous row.

| Eligible reports | Transfer | Archive-disjoint transfer | Development |
|---|---:|---:|---:|
| Reports | 228 | 157 | 10 |
| Needed for 80% | 183 | 126 | 8 |
| Prior hits | 63 | 47 | 4 |
| Plus unrestricted receiver path | 155 | 99 | 9 |
| Plus raw exact lines | 156 | 100 | 9 |
| Plus all remaining data views | 159 | 103 | 9 |
| Plus forward or backward calls within 24 edges | 162 | 105 | 9 |
| Plus unrestricted mixed-direction calls | 214 | 145 | 10 |

The three columns overlap because the middle column is a subset of transfer. The prior has a pessimistic tie policy. Counts use positive distances to expressions or methods, excluding the starting node itself. See [Whole](whole/Whole.java) and [Extra](whole/Extra.java) for the walks.

* The ten data views include value-only and receiver searches at depth 24 and unrestricted depth, wide calls, log only, role-matched exact lines, raw exact lines, raw frame methods and a production-only walk. The unrestricted views keep the graph's edge exclusions. A raw frame needs a unique file stem, method name and in-span line. A wide root starts at any call or throw in a matched method.
* ZEPPELIN-3818 is the sole extra opportunity from raw exact lines. ODE-177, SUREFIRE-1800 and MRELEASE-1022 enter with the wide roots. MASSEMBLY-333, PDFBOX-3377 and MARMOTTA-657 enter with directed calls. The mixed walk can change direction at each step. Mere connectivity can reflect a shared caller or utility.
* In the [manual behavior sensitivity](seventeenth-review.md), keeping all ten reports, only eight have an eligible edit. Prior plus unrestricted receiver covers six. Adding raw exact lines covers seven. EAGLE-471 has a behavior label outside both views. The two empty cases remain misses. These labels were reviewed after evaluation.

This bound applies only to the specified prior, path columns and nonnegative increments. It leaves room for changes to the prior, new graph edges, additional evidence or diagnostics that reject competing explanations. Even the much broader mixed walk leaves 14 transfer misses outside the union.

## Replay

Run from the atlas directory. The checks reconcile trees, counts, graph digests and root hashes using the published manifests. They do not repeat compiler execution.

```sh
perl atlas/line_ceiling.pl
perl atlas/line_ceiling.pl --cases
prove atlas/line_ceiling.t
```
