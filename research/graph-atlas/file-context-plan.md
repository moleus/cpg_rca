# File context experiment plan

Freeze on top of the [eighth replay](https://github.com/moleus/cpg_rca/commit/719b64d04ce10eafdc43269b645de6a13713ddeb) before scoring. Both cohorts are exploratory. Use all 313 previous and 28 clean eighth reports separately. Keep every candidate and the initialized score from [file budget](file-budget.md), including the contributions already assigned to tests and shared state. Reproduce the upstream and initialized target ranks. Neither labels nor review classes select a feature, a file or a weight.

## Fixed scores

Join within an issue on the exact candidate ID including path and method span. Only a candidate outside the original javac file manifest can receive a bonus. Group by full repository-relative Java path. A donor must belong to this same candidate list and file. Missing entries mean zero.

* D is the maximum of the four directed handoff strengths at zero-based indices 14 through 17 (use to writer and effect to reader, including events) and the shared carrier field indicator at index 4, capped at 1. Ignore the handoff entry unless index 0 marks title-independent retrieval. No lexical overlap or title fields enter D.
* T is the strongest direct call in the pre-existing matched tests, scenarios index 0. This includes the extractor's resolution discounts. Indirect test edges and the number of calls do not enter T.
* For each channel separately, self uses the candidate's own strength. Peer uses the maximum over **other** methods in that file, zero for an empty set. File uses the maximum of self and peer. No propagation across channels, files or repeated steps.
* Start with initialized. Add 0.035 times each selected strength, half the existing direct test coefficient. Compare self, peer and file, each with D alone, T alone and both. No support means no change. Keep the worst tied rank for the highest scoring target. Count Top-10 gains and losses against initialized. Also compare peer and file against matched self controls. No parameter search.

Report all cases, each pre-existing hypothesis class and the three evaluation strata (no eligible target, eligible target only in omitted files, eligible target already in the input). These strata use the answer for diagnosis only. Count supported candidates and supported eligible targets separately.

## Fixed file order

Keep every current file. Rank remaining distinct full paths by descending best initialized score with ascending path as tie breaker. Count the number of additions needed for the first retrieved target. Zero means already present and blank means no eligible target. Recheck the counts of files added and eligible targets covered at +5, +10, +20 and +40 per case against file-budget. Add +80, +160 and +320, and compute the smallest common cap per report to reach ceil(0.8 n) including misses in n. Report both cohorts separately and the cap satisfying both simultaneously. This is potential source availability only. It implies neither an additional path nor an improvement in rank. No graph rebuild.
