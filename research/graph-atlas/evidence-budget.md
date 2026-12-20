# Can reserving Top 10 slots recover the missed fixes?

[Full curve and changed reports](results/evidence-budget.csv) · [Evaluation](atlas/evidence_budget.pl) · [Sparse versus full tests](atlas/evidence_budget.t) · [Frozen result](whole/TWELFTH.md)

This is a retrospective check of the four signals already scored for 118 older reports and 26 new ones. The latter results were visible before this diagnostic. There is no new independent test here. The budget affects the final display only. All graph declarations compete.

For quota q, protect baseline positions through 10 − q. Admit up to q other methods in descending signal order, stopping at the first tie group that does not fit. Fill vacancies from the remaining baseline in baseline order. For baseline ties use the worst position after removing promoted methods. A promotion can never come from a signal block ending past position ten. Even if every protected method precedes it, fewer than the required slots would remain. This allows reconstruction from the published sparse ledgers.

| Reports | Signal | No promotions | 1 | 2 | 5 | 10 | Selected on other projects |
|---|---|---:|---:|---:|---:|---:|---:|
| Earlier 118 | Plain | 34 | 33 | 33 | 30 | 19 | 34 |
| Earlier 118 | Residual | 34 | 34 | 33 | 30 | 20 | 34 |
| Earlier 118 | Joint | 34 | 33 | 32 | 29 | 20 | 34 |
| Earlier 118 | Rotated | 34 | 33 | 31 | 26 | 13 | 34 |
| Twelfth 26 | Plain | 8 | 9 | 8 | 6 | 4 | 8 |
| Twelfth 26 | Residual | 8 | 9 | 8 | 5 | 5 | 8 |
| Twelfth 26 | Joint | 8 | 9 | 8 | 6 | 6 | 8 |
| Twelfth 26 | Rotated | 8 | 8 | 8 | 6 | 4 | 8 |

The last column maximizes hits on earlier reports outside the evaluated repository, breaking ties toward the smaller quota. All seven new projects were excluded from selection. Compared with the prior, this rule changes no hit decision. One slot would gain CONTINUUM-1513 in the new cohort in all three non-rotated variants. Even its plain source signal ranks the changed method second. This gain cannot be attributed specifically to a graph path.

An oracle retaining every initialized hit plus any miss with an edit in the first ten of plain, residual or joint signal alone could cover **41/118** and **10/26**. The only two additional new reports available to that rule are CONTINUUM-1513 and OMID-67. Even allowing every unrestricted receiver path in addition gives at most 16/26 in this cohort. The [full graph gate](whole/results/twelfth/twelfth-gate.csv) gives 15/26 for initialized or unrestricted receiver. CONTINUUM-1513 already has such a path. This limit applies to this evidence policy only. Other methods or new observations can reach further.

Reproduce with `prove atlas/evidence_budget.t` then `perl atlas/evidence_budget.pl | cmp - results/evidence-budget.csv`. The tests compare the sparse calculation with full selection for incomplete evidence, cutoff ties, multiple targets and no target.
