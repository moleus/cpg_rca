# Where the twenty-first intake loses information

The [prospective rule](twentyfirst-inputs.md) was fixed at [b6c2917](https://github.com/moleus/cpg_rca/commit/b6c2917da748a3009aa7c96bf812509a4102de5a) before fetching the reports. The [data audit](twentyfirst-acquisition.md) covers the report, revision and family screens. The [input hashes](https://github.com/moleus/cpg_rca/commit/c8d3c98c449b049466aaaeb73a6c74c107ae7583) were published before the [seven blind rankings](https://github.com/moleus/cpg_rca/commit/250a89e73f1e4a8a2f731decf353789bf4dd25f2). [The second run](https://github.com/moleus/cpg_rca/commit/97bb5c3ad94a1f31aef5bdbb076af61341d30d62) reproduced the sealed predictions. An edited method must rank at most ten even at the last position in its tie. Four baseline rankings and eleven state rankings have ties crossing this boundary.

## Full Java inventory

The [paired graph table](results/twentyfirst-graph-stages.csv) counts 178 parents, each under two observation policies. Totals below count each host once. Each snapshot uses every regular Java file, including tests and templates. Both nested Maven revisions were inventoried and [checked separately](whole/results/twentyfirst/modules.csv). Their code does not become a host method. This is Java coverage and cannot guarantee completeness for other languages, generated code, reflection, dynamically loaded code or runtime values.

* The same 92,450 Java paths yield 833,836 declarations, 825,908 with attributed method symbols. There are 17,118,821 nodes and 22,438,540 edges. There are 865 syntax diagnostics and 1,913,554 total diagnostics. A file can be present without resolving every declaration.
* The traversal accounted for 4,378,806 explicit invocations. Of these, 1,589,871 resolve to project methods, 1,141,720 to other executable symbols and 1,647,215 remain uncertain. Stratos and Sentry contribute 603,758 and 579,184 uncertain sites. An unresolved alternative must stay possible.
* The old observation projection and the complete projection retain the same files, methods and structural digest at each parent. The earlier six-log and ten-frame limits affect roots in the reference projection only. The complete projection has 282 matched log methods, 828 log calls, 1,206 frame methods, 10,559 frame calls or throws and 1,536 expression nodes on exact frame lines. One invocation or report may contribute more than one node.
* There are 834,039 candidates. The union keeps 202 additional keys for APLO-85 and one for TRINIDAD-1758 with no matching declaration. The [input audit](contacts45.md) separates file names, frame coordinates and matched methods. Among the 58 reports from six separate projects, 31 have log methods, 31 have frame methods, 19 have both and 15 have neither.

## Variable coverage

| Declaration | Mapped from syntax | Unbound in syntax census | Graph declarations | Bound reads | Bound writes |
|---|---:|---:|---:|---:|---:|
| Local | 801,728 | 11,070 | 801,728 | 2,193,723 | 187,279 |
| Parameter | 822,757 | 7,908 | 823,505 | 1,378,544 | 5,516 |
| Instance field | Combined below | Combined below | 180,140 | 676,564 | 268,905 |
| Static field | Combined below | Combined below | 167,196 | 753,236 | 172,009 |
| Fields combined | 347,336 | 4,698 | 347,336 | 1,429,800 | 440,914 |

The parameter total includes 748 additional records after attribution. The [graph audit](atlas/graph_stages.pl) verifies each snapshot's field reads against the load count and field writes against the store count. Across all four categories there are 5,635,776 bound accesses. Another 146,721 reads and 12,819 writes have no bound declaration. A variable may be present while its accesses, ownership or path to an observation remain uncertain. A static path between a store and a load also cannot establish that the same object was used or the write ran first.

## Results after the seal

The [independent stage check](atlas/target_stages.pl) reconstructs eligibility, paths and worst tied direct ranks from the [published evaluation](https://github.com/moleus/cpg_rca/commit/76be355e01aaf2685331faec26ae5e4ca824f6e5). For each registered order it checks the first edited position against the number of strictly better and equally scored candidates. The [stage summary](results/twentyfirst-target-stages.csv) and [individual reports](results/twentyfirst-target-reports.csv) keep zero-target and unanchored reports. In the tables, primary means the final audited difficult panel. The upstream cases table uses the name panel for that subset.

| Group | Reports | Direct edits | Earlier retrieval | Full pool | Earlier retrieval plus short receiver path | Registered hits | State hits |
|---|---:|---:|---:|---:|---:|---:|---:|
| All | 178 | 549 | 377 | 549 | 65 | 68 | 64 |
| Neither root | 62 | 178 | 161 | 178 | 0 | 36 | 36 |
| Separate projects | 58 | 149 | 88 | 149 | 22 | 16 | 16 |
| Strict remote, separate | 8 | 20 | 17 | 20 | 7 | 4 | 4 |
| Difficult, separate | 5 | 9 | 8 | 9 | 1 | 2 | 2 |
| Of those, at least three calls | 4 | 7 | 6 | 7 | 1 | 1 | 1 |
| Of those, no call path | 1 | 2 | 2 | 2 | 0 | 1 | 1 |

**The 80% target failed.** Four hits were required. Each order found one report from Sentry and one from Stratos, including the control. Removing Commons, allowing repeats or restricting to fixes outside the frame files leaves the same five reports. Each project alone falls short as well. In the 58 separate reports the gain on SENTRY-488 offsets the loss on STRATOS-1339. On all reports there are two gains and six losses. Crediting enclosing methods would raise state hits from 64 to 68 and from 16 to 20 on separate projects. Six reports have no directly changed pre-existing method.

All 549 direct targets had a file, declaration, expression and candidate. Earlier retrieval covered 107 reports. A hard intersection with the bounded receiver search leaves a target in just 25. Retaining all methods covers the 172 reports with labels. The hard intersection is a diagnostic only. This finding rules out that filter as a safe exclusion. Neither failure to follow a data path nor absence of a log line is sufficient to delete a method.

[The path ledger](results/twentyfirst-flow43.csv) joins the coordinate-free transfer descriptions to the actual numeric method IDs. In the complete view 179 direct targets have a stored path within 24 edges. Of those, 25 cross a field, including one path that uses both a static and an instance field in STRATOS-1529. Another 35 use locals or parameters without a field. The unrestricted traversal reaches 185 direct edits in 91 reports. The short traversal reaches 89 reports. Keeping just the first matched log and first matched frame gives 69. Keeping all stack matches alone gives 64. These are counts of reports with a path, independent of rank.

Among the 549 direct targets, 99 are themselves observed methods. For the other targets, 156 have a mixed call path only, 85 have both paths, one in MPLUGIN-336 has only a receiver path and 208 have neither. A report can contain several categories. These are static alternatives. Runtime causation remains unverified.

## Five direct patch checks

| Report | Registered → state | Closest mixed call / receiver | Behavior under review |
|---|---:|---:|---|
| [SENTRY-169](https://github.com/apache/sentry/commit/d40e5c4fb9a50e2d4f58cde82636c993ff468348) | 1 → 2 | absent / absent | Platform-specific configuration options for an IBM JDK |
| [SENTRY-1265](https://github.com/apache/sentry/commit/c29f19bda26dfdffc5cc37862c12caddcc1c68ad) | 46 → 41 | 7 / absent | Configurable renewal for a server process, with changes to defaults and tests |
| [STRATOS-362](https://github.com/apache/stratos/commit/891355731f9b0262aeadfb983fbd33e08cdf8c6a) | 3 → 3 | 4 / 16 | Representation of subscription settings across a persistence boundary |
| [STRATOS-849](https://github.com/apache/stratos/commit/1c1e9ad7c5f50ee60e17c9c0769c4c6972fa04f4) | 151 → 191 | 6 / 41 | The patch removes a copy of load balancer properties during subscription |
| [STRATOS-956](https://github.com/apache/stratos/commit/37bfda451e73a746e167a17249a84d2a5f526b4d) | 205 → 198 | 9 / absent | A missing service group used to return normally. The change reports an error on the absent branch |

Each column takes the best value across direct edits. In STRATOS-956 call distance nine and the better state rank belong to different methods. The distances may pass through other callers and need not equal the number of steps in the deployed service chain. The 32 recognized log records for STRATOS-849 include monitoring and rule evaluation. There is no recognized stack coordinate. A 41-edge path establishes static reachability to ID 4372. The report cannot establish that the copied properties caused this execution. In SENTRY-1265 the best of three state ranks is 41. The score does not isolate a particular configuration decision.

STRATOS-362 is the only one with a short data witness. The [16 transfers](whole/results/twentyfirst/variable-census/paths.csv) for ID 2694 include three argument edges, three uses, two store/load pairs and two returns. STRATOS-849 is the only additional difficult report with an unrestricted receiver path. Even selecting the best of all seven orders per report with hindsight and granting every remaining report with such a path a hit would give three of five. This is a bound on that particular rescue rule. Other inputs or rankings can exceed it.

## Reproduce the checks

Run `prove atlas/target_stages.t atlas/flow43.t atlas/root_contacts.t` from graph-atlas. The tests reproduce the stage and transfer tables without Java. For the same comparison on the prior intake see [20 stages](results/twentieth-target-stages.csv) and [20 reports](results/twentieth-target-reports.csv). The [graph build](whole/TWENTYFIRST.md) runs on the cloud worker.
