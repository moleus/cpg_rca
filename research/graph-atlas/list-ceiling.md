# How many failures can a different choice of list resolve?

**25 of 79 reports** have a hit in at least one of the eleven [complete rankings](whole/results/alternatives/cases.csv). The target requires 64. No rule confined to those Top 10 lists can supply an edited method for the other 54 reports. A method below ten on every list could still succeed with a different score over the full inventory.

[Issue decisions](results/list-cases.csv) · [Per-project comparison](results/list-ceiling.csv) · [Cutoff audit](whole/results/alternatives/thresholds.csv) · [Additional distance controls](whole/results/alternatives/distance-cases.csv)

## Retrospective comparison

The two groups were already scored when we designed this test. Count one hit for a report if any uniquely mapped edit has worst tied rank at most ten. The union gives an oracle ceiling. Voting gives ten points to rank one, nine to rank two, down to one point at rank ten. Other candidates earn zero. Score ties receive the last place in their block. The core vote includes the initialized prior, the checked first path and the unrestricted compatible walk. The eleven-way vote includes the other eight specifications of [the walk comparison](whole/ALTERNATIVES-PLAN.md). Correlated specifications can multiply the influence of a repeated signal.

| Cohort | Prior | Checked | Walk | Core vote | Eleven votes | Core union | Eleven union | With five extra controls |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Historical 153 | 46 | 44 | 42 | 45 | 47 | 52 | 54 | 55 |
| Fourteenth 79 | 22 | 23 | 23 | 24 | 24 | 25 | 25 | 25 |

The eleven-way vote gains five historical hits and loses four relative to the prior. On the 79 it retains all prior hits, including DRILL-4964, and gains PIG-174 and PIG-416. It misses DRILL-5032. There, an edited method reaches tenth with the unrestricted walk after ranking 355th with the checked score. In PDFBOX-1323 the reverse tradeoff is visible. The same best edited method keeps its score but falls from seventh to eleventh as four others move above it. The vote retains that hit. The [paired shifts](whole/results/alternatives/transitions.csv) record the exact scores.

The eleven lists contain only 76 of the 704 historical edited methods and 33 of the 325 later edited methods. Eighteen later reports succeed on all eleven variants. All 25 successes appear on at least two lists. Adding the five distance controls expands the historical union only for FALCON-1702. This analysis leaves the [next transfer protocol](fifteenth-inputs.md#locked-comparison) unchanged.

## Independent check

The compact input contains every edited method and every candidate ranked in ten anywhere. Verify the number of selected methods and the end of every included tie against each of 2,552 cutoff records. For a tie extending below ten, exclude the entire tied block. Compute votes using just the ranks. Then recover the best rank from edit flags and cross-check against both the full report ledger and the thresholds. For the five extra controls only the report ranks are needed. They play no part in voting. Every evaluated case contains at least one mapped edit. The hit definition remains a proxy for causal localization.

```sh
prove atlas/list_ceiling.t &&
perl atlas/list_ceiling.pl "$W/list-ceiling.csv" > "$W/list-cases.csv" &&
cmp results/list-ceiling.csv "$W/list-ceiling.csv" &&
cmp results/list-cases.csv "$W/list-cases.csv"
```
