# Which misses could agreement recover?

**Only 41 of the 153 registered misses have even one edited method that could cross the original cutoff under the half-weight agreement rule.** Allowing all 41 to win while protecting all 75 original hits gives at most 116 of 228. The target needs 183. The actual change was four gains and three losses. Even a perfect choice among paths with positive credit and an unlimited bonus would stop at 132, provided promotions still require both data and call credit on the same eligible method.

[Per-report counts](results/signal-limits.csv) · [Reader](atlas/signal_limits.pl) · [Independent arithmetic](atlas/signal_limits.t) · [Observed effects](whole/PATHMASS-TRANSFER.md) · [Earlier bound](bonus-ceiling.md) · [Promotion from any rank](contrast.md)

## Successive restrictions

The table gives *upper bounds* that keep every registered hit. For missed reports count an incident if at least one of its edited methods passes the named test. Paths must terminate on a declared production method outside the roots. A call path may mix directions and a data path may use a broader receiver relation. Neither establishes that the method ran. The 157 reports have no known archive overlap and remain historical.

| Idealized rescue rule | All 228 | Disjoint 157 |
|---|---:|---:|
| Call or data path | 215 | 145 |
| Call path | 212 | 144 |
| Data path | 159 | 101 |
| Both paths to the same edit | 156 | 100 |
| Both credits positive on that edit | 132 | 89 |
| Both positive and half-weight budget sufficient on that edit | 116 | 83 |
| Either positive with half-weight budget | 153 | 112 |
| Either positive with unlimited budget | 212 | 144 |
| Required for four fifths | 183 | 126 |

The [earlier bound](bonus-ceiling.md) could pair the rank of one edit with the path of another. Here each rank, path, eligibility and nonzero credit must belong to the same edit. Check the original cutoff in each receipt, taking the end of the tie at ten. Give an edited method the best conceivable signal, rank one in both channels. Add half of 1/11 to its reciprocal rank with offset ten. Grant even an exact tie with the original cutoff as a success. The registered score never lowers the score of any competitor, so failing this test precludes a hit. For the either-channel comparison assume the same maximum bonus. Changing the score or moving competitors down can escape these bounds.

## What actually happened to the 153 misses

| First obstacle or outcome | All | Disjoint |
|---|---:|---:|
| Neither path | 13 | 12 |
| Only call paths | 56 | 44 |
| Only data paths | 3 | 1 |
| Both paths but no edit with both credits positive | 24 | 11 |
| Positive on both, even maximum bonus insufficient | 16 | 6 |
| Could pass the ideal cutoff, still missed | 37 | 27 |
| Gained | 4 | 3 |

Every report has an eligible edit. No report had paths of both kinds exclusively on different edits. A zero credit can come from the finite propagation horizon or rounding. [Per-method attrition](whole/results/pm-transfer/evaluation/attrition.csv) distinguishes these. The final 37 misses can also reflect weak channel ranks, competition or ties. Reweighting cannot add the missing paths.

The [tests](atlas/signal_limits.t) check both starting orders. They recompute the bound with reciprocals on all 242 reports including the 14 development reports. Each output column between `eligible` and `full` counts methods before any baseline retention. The table above is a report-level union with the baseline. Development data are excluded from both tables.

```sh
perl atlas/signal_limits.pl | cmp - results/signal-limits.csv
prove atlas/signal_limits.t
```
