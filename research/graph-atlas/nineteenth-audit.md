# Nineteenth intake · one hit in six independent reports

The [policy](nineteenth-inputs.md) required five hits. The primary ranking and its comparator both found WAVE-333. No primary report improved from a miss to a hit. Three secondary rankings found WAVE-332 too, so **two of six** is the most that selecting among these 14 lists with hindsight could achieve. Both hits are from one repository. These six cases provide little precision and no evidence of an 80% recall rate.

The [registration](https://github.com/moleus/cpg_rca/commit/9db044665ba143cfe3a648ea761e949f9cf55c24) precedes the [graph inventory](https://github.com/moleus/cpg_rca/commit/7658e43110ffce9a388ed3cfcc69f77a252c7d6d), [score receipts](https://github.com/moleus/cpg_rca/commit/fb3183219ddc07af8d3203646ae88868fd38a6e5) and [label evaluation](https://github.com/moleus/cpg_rca/commit/9ca987fc6426e16855524eb9d163c052a44b3234). Scores cover all 70 parents. [Independent checks](atlas/nineteenth_review.t) join each of 980 published Top 10 sets to method IDs, reconstruct each best edit rank, check the last occupied rank for ties and recheck masks against the acquisition records. Label membership includes all matched method spans. See [the full diff audit](file-coverage.md) for a limitation of that label.

## Where the correct methods go

The [file graph](file-coverage.md) and [compiler audit](results/nineteenth-coverage.csv) agree on the 140,369 regular Java paths. The original observation settings limited log and stack roots. Both settings process every file, including tests and generated sources. All 70 graph digests match between those views. Each snapshot contributes its own occurrences.

| Stage | All parents | New projects | Independent primary |
|---|---:|---:|---:|
| Reports | 70 | 45 | 6 |
| Java files | 140,369 | 43,410 | 10,460 |
| Method declarations | 1,592,790 | 746,967 | 133,913 |
| Declarations with a bound symbol | 1,589,928 | 744,364 | 133,605 |
| Selected edited methods | 141 | 88 | 11 |
| In the initial retrieval | 67 | 46 | 9 |
| In the full graph with an expression and mapped to a candidate | 141 | 88 | 11 |
| Positive mixed call distance | 49 | 26 | 8 |
| Value or receiver path within 24 steps | 61 | 35 | 2 |
| Value or receiver path without the cap | 67 | 41 | 5 |
| Left by the hard filter | 18 | 11 | 2 |

The path rows are parallel diagnostics. The ranking always retains the full candidate table. On the six primary cases only two reports would retain any edited method after filtering. Neither would reach the Top 10 of that filtered ranking. The uncapped data walk reaches at least one edit in three reports. It still cannot justify pruning the other three.

### Variables and unresolved edges

The graphs include 1,813,677 local declarations, 1,536,551 parameters, 436,894 instance fields and 245,070 static fields. The [variable census](whole/results/nineteenth/variable-census/cases.csv) cross-checks declaration syntax against graph records. Of 4,020,561 syntactic declarations, 4,016,434 map and 4,127 have no resolved symbol. Counts of syntactic occurrences and graph declarations need not coincide. The graph records 13,181,799 bound accesses and 407,654 unbound ones. Of 8,337,794 explicit calls, 4,578,707 connect to source, 2,317,631 resolve elsewhere, 1,441,453 are uncertain and three were unvisited. These numbers rule out complete semantic coverage.

The [root comparison](results/nineteenth-root-effect.csv) initially flagged LUCENE-7538. Its number of edited methods at positive mixed call distance drops from five to three as frame methods expand from ten to 31. The two remaining edits, IDs 9420 and 10435, are now frame roots at distance zero. [The traversal](whole/Extra.java) emits only positive distances. The audit now records direct hits separately and checks their union with the positive paths. All five edits remain reachable.

## Ranked methods

The [case table](whole/results/nineteenth/evaluation/cases.csv) uses the best rank among edited methods, with ties charged to the last position. A dash denotes no route. Mixed calls can change direction. Neither walk proves that the incident followed the path.

| Report | Retrieved / edited | Call steps | Data steps | Initial | Registered | Primary | Exact data |
|---|---:|---:|---:|---:|---:|---:|---:|
| COCOON-2076 | 1/1 | 1 | 2 | 194 | 92 | 30 | 36 |
| GERONIMO-586 | 0/1 | — | — | 15,846 | 3,742 | 3,786 | 3,788 |
| JOSHUA-287 | 4/4 | 2 | — | 36 | 64 | 73 | 89 |
| TRAFODION-5 | 1/1 | — | — | 78 | 80 | 111 | 118 |
| WAVE-332 | 1/1 | 1 | 2 | 21 | 21 | 13 | 6 |
| WAVE-333 | 2/3 | 2 | 30 | 19 | 9 | 10 | 10 |

Four of these six off-stack reports are just one or two steps away when mixed directions are permitted. There are no cases at finite distance three or higher. Both disconnected cases miss. The [unrestricted historical group](strict-depth.md) has 145 distant or disconnected cases and remains a separate retrospective analysis.

Across all 45 reports from separate projects, the comparator scored 12 hits and the primary scored 11. THRIFT-3964 fell from 10 to 12 with no offsetting gain. Six reports in this wider denominator have no matched edit. The 20 related-project cases and five renamed Causeway cases are separate. Neither Causeway primary case hits. CAUSEWAY appears twice in the project manifest because the ordinary intake contributed zero pairs and the legacy-key search contributed five.

[Reducing observations](whole/results/nineteenth/evidence/effects.csv) to the first matched log and frame retains a root in all 27 new-project reports that had one. Yet the number with a receiver route within 24 edges falls from 22 to 16. The two short paths in the primary panel, COCOON-2076 and WAVE-332, both cross a method return. Keeping only the first matched log and frame loses the Cocoon path. Preserving an entry point alone is insufficient.

## Verify the published stages

```sh
shasum -a 256 -c results/nineteenth-lock.sha256
shasum -a 256 -c whole/results/nineteenth/seal.sha256
perl atlas/panel_coverage.pl | cmp - results/nineteenth-coverage.csv
perl atlas/root_effect.pl nineteenth | cmp - results/nineteenth-root-effect.csv
prove atlas/nineteenth_files.t atlas/nineteenth_review.t
```

The [coverage script](atlas/panel_coverage.pl) checks the source, compiler, per-view access counts, edge totals, candidate union and funnel. The independent ranking check uses the published scores' digests, boundary counts, IDs and edit tables. Recomputing numeric scores from source additionally requires the pinned inputs and cloud replay described in the worker scripts.

[Return-path checks](observation-probes.md#two-observed-return-paths) cover a field read at DispatcherServlet line 125 returned to line 62 and a local read at MemorySearchProvider line 133 returned to line 110. Both take two graph steps in both views. The shortest witness begins at a read. Its edge counts alone cannot identify who populated the field or whether two references point to the same mutable object.
