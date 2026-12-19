# Follow-up plan for the 28 reports

After seeing the fixed-depth and exact-line metrics, test three further explanations for missed paths. Keep the same all-source graph, candidate lists, initialized prior, tie handling and 0.32/(3+d) bonus. These are exploratory checks. Each replay must match the original graph digest.

1. Does a depth cap hide paths? Remove the depth limit for values, receiver and undirected method calls. Check the original distances to 24 and every missing short path. Report the farthest shortest paths and the additional reachable targets and candidates.
2. Is an observation missing? For the receiver search keep log roots only, stack methods only, the first available method in each archived list or both first methods. Order is the stored extraction order and need not be chronological. These interventions measure changes to the graph bonus only, since prior scores already contain evidence. They cannot estimate the exporter loss rate or replace a recollection of logs.
3. Do file and line numbers in the reported frames help beyond the ten stack methods? Use every available distinct stem, method name and line in the eighth frame projection. Require a unique enclosing declaration across the source tree. Separate unresolved or ambiguous locations from lines with no eligible expression. Measure exact lines and all calls or throws within those matched declarations, each in combination with the original logger calls. Projected data omit package names and can come from different releases. A match does not establish a dynamic call.

Check whether full graph paths use nonproduction source as an intermediary by restricting receiver traversal to the historical production predicate while retaining the all-source attribution. This differs from recompiling only production files. Keep all excluded methods in the ranking with zero bonus.

Rebuild with `sh build.sh`, run `python3 -Bm unittest test_whole test_extra`, then `python3 -B run.py --detail --extra --scopes all --out extended`, `python3 -B extra_score.py` and `python3 -B verify_extra.py`. Use a separate output directory because completed projections are skipped. The published sparse distances use the integer method IDs in new-methods. Absent IDs have -1 in every extra column. The offline check joins the entire method inventory, independently recovers short paths and reranks the original candidates. Methods with nonunique path, span and name stay in the inventory but are excluded from exact joins. The path tokens in the balanced witnesses identify source node, edge kind and call site, then end with the root node.

## Eighth results

All 28 graph digests matched the primary build. Independent syntax enumeration gave 24,422,435 occurrences, 24,383,991 parent links and 38,444 roots. The original visitor missed 1,354 of 2,161,870 explicit call and creation sites. The independent lookup found eight other executables and 1,346 unresolved sites. Zero additional source targets could be confirmed. See the [complete missing-site list](results/new-missed.tsv.gz) and [diagnostics](results/new-extra-build.csv).

Only 12 reports have projected frame triples. There are 87 distinct triples counted within reports. Nine fail to map by file stem, method name and line, 78 map to one declaration, 66 to an eligible expression. Each of these 12 reports has at least one such expression. There is only one matched method beyond the previously marked methods. A line outside the pre-fix declaration can reflect code version mismatch, generated code, parser coverage or a different project. No missing fraction for the original runtime stream can be inferred.

| Traversal | Reachable methods | Reachable candidates | Reports with target | With eligible target | Top-10 |
|---|---:|---:|---:|---:|---:|
| Logs only | 8,513 | 1,714 | 6 | 6 | 8 |
| Stack methods only | 13,606 | 3,805 | 6 | 6 | 8 |
| Both sets, 24 steps | 20,502 | 4,965 | 9 | 9 | 8 |
| Both sets, unlimited | 72,969 | 11,892 | 14 | 13 | 8 |
| Both sets, matched calls | 12,470 | 3,328 | 8 | 8 | 8 |
| Both sets, production walk | 14,972 | 4,888 | 9 | 9 | 8 |

The five newly connected reports have shortest distances of 31 in SQOOP-2896, 32 in SQOOP-2779, 44 in AIRAVATA-2822, 82 in CAY-1050 and 84 in AIRAVATA-882. SQOOP-2779 lacks an eligible target. The unrestricted values-only traversal reaches eight reports, the same count as the limited one. Matched-call search rejected 57,598 transitions. It lost 8,032 previously reachable methods and lengthened 947 paths. No case hit the state cap. The lost target path has a [verified call mismatch](DETAIL.md). Reachability counts use unambiguous method IDs only. Rankings apply a small increment to the same frozen initialized scores. Neither the prior scores nor the full upstream observation pipeline were recomputed under these ablations.

[Distances](results/new-extra.tsv.gz) · [Balanced witnesses](results/new-balanced.tsv.gz) · [Per-report ranks](results/new-extra-ranks.csv) · [Control summary](results/new-extra-summary.csv)
