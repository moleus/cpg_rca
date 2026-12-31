# Method retrieval protocol, synthetic pilot

This design was written before running the comparisons. It is an exploratory engineering check with authored workloads. It has no external preregistration or real incidents.

## Questions

1. Does prioritizing exact, qualified stack frames over fielded retrieval help when the failing line is the mutation? Can it mislead when an earlier producer has returned?
2. Can one directed step from visible methods recover omitted producers under a three-method inspection cap? Compare the same ordering with shifted destinations to isolate adjacency from extra slots.
3. How much does that conclusion depend on retaining the traceback? Replay identical incidents after deleting the stack channel only.

## Fixed design

* Four small Python operations, five methods per operation. All 20 methods of each buggy snapshot are always eligible. No history, training, parameter sweep, candidate expansion, LLM or network. No comparisons between independent candidate sets.
* Three one-method mutations per operation. Immediate exception, later exception after a producer returns, and wrong value with no exception. Keep all 12 cases. Confirm intended exception sites and outcomes independently, fail on bad fixtures. Run clean inputs as controls. Expose one short operation-specific report to all three cases of each operation, plus the observed messages and application frames from the broken run. Labels are mutation sites, one per case. No clean source, gold, error category, mutation metadata, after-fix evidence or case IDs in ranking. The source of the broken run is the snapshot. Record predictions before joining the oracle.
* Compare flat BM25, BM25F (method name weight 2, code 1, title weight 2, remaining fields 1), then BM25F with exact frames first in innermost-first order. Use k1 = 1.2 and b = 0.75. Fields use distinct query terms with maximum weight across fields. Drop exact duplicate term occurrences in the query.
* Keep all exact frames first. If none resolve, retain the first positive BM25F result. For the graph arm, promote their direct internal callees next and preserve the lexical order within each tier. Negative controls use every nonzero cyclic shift of target identifiers in a deterministic hash order, preserving the number of outgoing destinations per source and the distribution of incoming counts. Shifted self-edges are inert when they target a seed. This intervention cannot change top-1.
* All arms rank the same corpus. Emit three names including tied positions, break ties by the same SHA-256 order of full method identifiers. Abstain on all-zero evidence. Flag ties across the inspection boundary. Score missing predictions as zero. Primary measure is Hit@3. Also report Hit@1, truncated reciprocal rank at 3 and per-case ranks. With a single target Hit@3 equals Recall@3. Report paired wins, losses and ties for Hit@3, alongside separate full and stack-removed results. Never pool repeated observations as additional faults.
* No significance tests or real-world performance claims. The graph is extracted from a deliberately simple Python AST using the repository FLOW shape. No claim of Joern fidelity or realistic prevalence.
