# How far are the edits from the observed methods?

The [per-report audit](results/strict-depth.csv) uses the shortest positive distance to **any** of the selected edited methods. [Extra.java](whole/Extra.java) walks both forward and reverse method calls from all matched roots until the queue is empty. A walk can change direction. It does not establish a feasible stack. A missing path is relative to that graph. It can reflect missing edges, an unrelated patch edit or communication through state. We classify a report as distant only if every reachable edit is at least three edges away and there is at least one reachable edit. A second group has no reachable edit. Both exclude any hit within one or two steps.

This is a retrospective split of 228 historical reports in 46 repositories. Only the evaluator sees which group contains the correct answer. Development data from intake 17 were removed. The disjoint subset excludes repositories shared with the supplied archives. Results here cannot validate a fresh policy. A hit means at least one selected edit at worst-tie rank 10 or better. Some labels are incidental changes or logging changes.

| Group | Reports | Hits needed | Hard filter | Registered | PathMass | Contrast | Best of 86 with labels |
|---|---:|---:|---:|---:|---:|---:|---:|
| One or two steps |83|67|28|36|38|34|47|
| At least three |123|99|9|33|32|27|37|
| No call walk |22|18|0|6|6|6|6|
| Last two groups combined |145|116|9|39|38|33|43|
| Of those, disjoint |101|81|8|29|29|25|33|
| All reports |228|183|37|75|76|67|90|

## Where coverage is lost

The [method and variable inventory](distant-coverage.md) shows that the difficult 145 in 42 repositories account for 193,181 Java file occurrences. All 650 edited declarations map in the full inventory of 1,985,920 candidates, including 30 unmatched candidates retained from retrieval. Retrieval alone found 393 edited declarations across 116 reports. An expression exists in 643 edited declarations across all 145 reports. The mixed call walk reaches 529 edits in 123 reports. Extending the backward dependency walk with receivers reaches 171 edits in 58 reports. Requiring [consistent returns](return-coverage.md) leaves 40 reports with a route. These are parallel checks, not successive restrictions on one set.

The [historical hard filter](whole/ninth_replay.py) requires a unique retrieved method and a positive receiver distance within 24 edges. It retains just 35 edits in 22 reports. It drops all edits on 30 of the 39 registered successes. Even an ideal ranker after that filter cannot reach the requested 116. Keep missing or ambiguous links available to ranking. A missing dependency is insufficient evidence of impossibility.

Three reports have a receiver route without a call walk. [DRILL-2590 and DRILL-3554](cast-effects.md) have a 24-edge route and a 26-edge return-checked route. In the latter the decisive change was in a static initializer. FALCON-2125 has a 90-edge route and no verified return-consistent route. None of the three reached Top 10. Finding a path alone does not establish that the edited method caused the failure.

## Changing the starting observations

The [paired comparison](results/root-effect.csv) checks the source manifest, parsed file and declaration counts, retrieval, mapping and candidate counts for every report. Both builds use all regular Java paths. The old control takes six log methods and ten stack methods at most and no observed lines. The unrestricted build uses all matched methods and available lines. The software applies the control limits only when choosing starting observations.

| Input or outcome | Control, 228 | Full, 228 | Control, difficult 145 | Full, difficult 145 |
|---|---:|---:|---:|---:|
| Matched log methods |514|577|295|327|
| Matched stack methods |921|1787|459|735|
| Observed lines |0|3412|0|1723|
| Edited methods connected by calls |870|870|529|529|
| Edited methods reached with receivers |377|384|170|171|
| Edits left after hard filtering |150|153|35|35|
| Top 10 after hard filtering |38|37|9|9|

QPID-6865 gains its first receiver route. SYNAPSE-1015 gains five and PIG-416 one. Only the first report is in the difficult subset. LENS-439 goes from 8 to 11 under hard filtering. Observed lines have separate diagnostic walks and are absent from the mixed call walk. Unchanged counts do not prove that the sets or distances were unchanged.

## How much can switching rankings recover?

[The comparison](results/rank-frontier.csv) joins by issue, candidate ID and starting model. It checks all 1,027 edit labels against 43 complete orders for each of two starting models. Per model these consist of one baseline, 16 route variants, eight line variants, 13 PathMass variants and five contrast variants. Repeated baselines and the repeated half-weight rule are removed. Five line columns with missing ranks are excluded. The 86 columns need not give 86 distinct orders on each report. The evaluator selects each report's best rank after seeing every label. This bounds systems that choose one of those lists or select within their Top 10 union. It says nothing about a new scoring function using lower ranks.

Even this choice reaches just 73 difficult reports if it can look 100 places deep. Reaching 116 requires a list depth of at least 599. Among the 101 disjoint difficult reports it needs 643 places to reach 81. Of 40 difficult conversion reports only 11 are in the Top 10 union. The [family table](results/depth-summary.csv) also shows 3 of 15 for planning and 4 of 21 for validation and checks. Labels describe patch hypotheses and can be wrong.

On the 145, PathMass moves ROL-1916 from 11 to 8, CONTINUUM-1105 from 10 to 11 and DRILL-405 from 10 to 14. Most of the missed edits need an independent reason to outrank methods that appear close to the observation. The [next test](distance-plan.md) changes this ordering directly.

## Reproduce from this directory

```sh
perl atlas/rank_frontier.pl | cmp - results/rank-frontier.csv
perl atlas/strict_depth.pl | cmp - results/strict-depth.csv
perl atlas/root_effect.pl | cmp - results/root-effect.csv
perl atlas/depth_summary.pl | cmp - results/depth-summary.csv
prove atlas/strict_depth.t
```

[Depth extraction](whole/depth19.py) reads the original stored streams for each report. The tables above require only the published identifiers, distances, ranks and graph audits.
