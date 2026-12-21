# Which data and call edges are in the published graphs?

[Complete counts](results/edge-inventory.csv) · [Cross-check](atlas/edge_inventory.pl) · [Independent source census](recent-stages.md) · [Missing paths by review tag](reach-bounds.md#where-240-difficult-reports-fail) · [Ordering limits](project-observations.md#seven-complete-intakes)

Across seven intakes, the verifier pairs both observation views on 1,534 reports. It requires the pinned tree, full Java manifest, graph digest, inventory, variable counts, invocation partitions and 20 edge classes to agree. Each row contributes one graph to the totals. A file or method can recur across different snapshots. Whole archives count all regular Java paths, including tests and sources with diagnostics. The counts measure graph coverage. They cannot establish that the graph models every execution.

| Stored quantity | All 1,534 | Difficult 240 | Latest difficult 8 |
| --- | ---: | ---: | ---: |
| Java paths parsed | 1,763,703 | 312,536 | 15,510 |
| Methods | 18,087,009 | 3,271,434 | 158,570 |
| Methods bound by compiler | 17,721,199 | 3,213,751 | 157,807 |
| Nodes | 412,188,904 | 68,872,308 | 4,706,139 |
| Edges in the value graph | 558,376,315 | 92,410,019 | 6,790,649 |
| Local declarations | 20,885,231 | 3,397,683 | 206,152 |
| Parameter declarations | 17,793,938 | 3,088,712 | 174,332 |
| Instance field declarations | 4,492,397 | 817,099 | 62,628 |
| Static field declarations | 3,122,246 | 545,358 | 24,251 |
| Bound reads and writes | 136,098,218 | 22,656,613 | 1,726,990 |
| Unbound reads and writes | 3,659,759 | 650,526 | 41,077 |
| Explicit call sites | 103,775,488 | 17,244,578 | 1,176,368 |
| In-project target | 47,242,967 | 8,148,287 | 575,565 |
| Other executable target | 28,235,900 | 4,438,644 | 233,509 |
| Uncertain target | 27,898,094 | 4,598,475 | 367,294 |
| Unvisited site | 398,527 | 59,172 | 0 |

Counts of declaration nodes include entries without a matching source declaration. The [latest independent census](results/fifteenth-stages.csv) finds 173,896 matching parameter declarations and 436 additional graph parameters. It also finds 677,172 reads and 61,045 writes of locals, 471,601 reads and 109,124 writes of instance fields and 133,716 reads and 24,648 writes of static fields. Both forms of field and the locals participate in edges. The counts cannot identify which write a particular execution read.

## Does resolving a call guarantee an edge between methods?

[The builder](whole/Whole.java#L237-L262) counts an explicit syntax site only on the first visit to that tree. It also processes other visits, recorded as `syntheticSites`. When the target resolves to a project method, it increments `sourceCalls` for both groups. It adds a method edge only if a current caller method exists. An initializer can fall outside a method. Value edges have a separate emitter.

For a parent, let E be the number of explicit sites resolved in the project, S the number of all internal-target visits and M the number of method edges. The estimated number of internal-target visits lacking a caller is S − M. At most M explicit sites can have a method edge. Thus the estimate for **explicit** internal sites lacking a caller lies between max(0, E − M) and min(E, S − M). Sum the per-parent bounds. Subtracting pooled totals first would let excess edges from one project hide losses in another.

| Cohort | Internal visits | Method edges | Estimated explicit range without caller | Reports with positive lower bound |
| --- | ---: | ---: | ---: | ---: |
| All | 47,424,141 | 46,452,360 | 790,853–971,781 | 1,387 |
| Difficult | 8,181,260 | 7,996,687 | 151,600–184,573 | 229 |
| Latest difficult | 576,765 | 569,897 | 5,668–6,868 | 8 |
| OODT-7 | 12,674 | 12,611 | 22–63 | 1 |

A missing owner is different from an unresolved target. Neither implies the loss of a route to an edited method. For example, [OODT-7](oodt-value.md) needs the right log site and collection transfers even with all 6,286 declarations present.

### Measuring the gap directly

The [instrumented replay](whole/CALL-CONTEXT.md) reproduced the eight original graph hashes. The 6,868 visits without a caller comprise 6,180 explicit internal calls and 688 other visits. For OODT-7 the split is 38 and 25. The [independent check](atlas/call_context.t) verifies the 96 cells against the original totals, each earlier interval and the recorded site identities.

Of the 6,180 explicit calls, 5,656 occur in static field initializers including enum constants, 372 in instance field initializers, 150 in static blocks and two in instance blocks. The closest syntactic container does not establish execution order. In particular 43 calls occur inside lambdas. The value graph retains at least one argument or return edge for 5,716 calls. A receiver-inclusive search visits 1,173 of their call nodes.

No recorded internal call without a caller directly targets any of the 20 edits, checking both method ID and source key. Among the 14 edits with incoming explicit calls from a method, ten have a receiver-inclusive path. Among six without one, a constructor in HOP-4059 still has such a path. Missing caller identity cannot directly explain these misses. Indirect effects and unresolved targets remain open. No missing calls were inserted.

Run `perl atlas/edge_inventory.pl | cmp - results/edge-inventory.csv` in the atlas directory. This uses the published per-graph receipts. The twelfth intake omits the indexed buffer column. The verifier fills zero for this column only and requires the edge sum to equal the recorded total.
