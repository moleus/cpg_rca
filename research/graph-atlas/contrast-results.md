# Two unrestricted promotions displace eight hits

**Reject the direct contrast rule on these historical cases.** On 228 reports it gains none and loses eight. Its two leaders change the first ten in 226 reports. In only two reports does a selected method match any edit. Both already have an edit in the first ten. The call nomination alone selects no edited methods.

[Plan](contrast.md) · [Frozen predictions](https://github.com/moleus/cpg_rca/commit/f094e3f61876dfe9ac3a1da2b72bcd755e911a92) · [Labels joined after replay](https://github.com/moleus/cpg_rca/commit/5cabd59d0cb0bee0e324c9c351a15c219b8af2d2) · [Summary](results/contrast-score.csv) · [Per report](whole/results/contrast-transfer/cases.csv) · [Per edit](whole/results/contrast-transfer/edits.csv)

## Historical reports

The [cloud replay](atlas/contrast_replay.py) covers both starting orders and seven alternatives including the baseline, totaling 46,243,092 positions across 14 development reports and 228 historical reports. The base and half-weight order must match the [previous run](whole/PATHMASS-TRANSFER.md) at every position. The [independent summary](atlas/contrast_score.pl) checks receipt offsets, ranks against the original digests, membership of both nominated sets, promotions and displacements of edited methods, and every reduced rank. Each report counts once. Tied scores receive their last position.

| Rule | Registered hits | Wins / losses | Disjoint 157 | Initialized hits | Registered MRR@30 estimate |
|---|---:|---:|---:|---:|---:|
| Original | 75 | 0 / 0 | 53 | 63 | 0.1522 |
| Half weight | 76 | 4 / 3 | 55 | 65 | 0.1486 |
| Full weight | 69 | 7 / 13 | 53 | 64 | 0.1471 |
| Unadjusted nominations | 69 | 1 / 7 | 50 | 60 | 0.0926 |
| Source alone | 71 | 0 / 4 | 52 | 61 | 0.1084 |
| Call alone | 71 | 0 / 4 | 52 | 61 | 0.0962 |
| Both adjusted nominations | 67 | 0 / 8 | 48 | 57 | 0.0835 |

There were 189 double nominations, 38 single nominations and one abstention. Of 390 new entries in the first ten, the only selected edit entering from below ten was method 17303 on DRILL-3714, from rank 466. Another edit already held first place. On MARMOTTA-298 the edit moved from eight to one. The unadjusted control rescued FALCON-702 from 143 to two. Adjusting for other channels removed that gain.

BROOKLYN-120, MPIR-158, MPMD-320 and SCM-216 moved from nine to eleven. CONTINUUM-1105, DRILL-405, PIG-315 and PIG-416 moved from ten to twelve. All seven affected repositories lost hits. The exact two-sided project sign probability is 0.015625, descriptive given the number of rules and prior looks. Five losses remain outside the archive. Across the [review groups](target-families.md) there were three losses in conversion, two in planning, two in state and one in lifetime. No group gains an additional report.

## Development and reproduction

On [the earlier projects](whole/results/contrast-dev/cases.csv), intake 17 stays at 4/10. Restricting to behavior edits changes 1/10 to 2/10 through EAGLE-491, where a different edit already gave a hit. Intake 18 loses ACE-307 from nine to eleven, taking 2/4 to 1/4. These examples were known before design.

Run the two passes in the [protocol](contrast.md) with the linked receipt commit. The following checks need only the committed tables.

```sh
perl atlas/contrast_score.pl | cmp - results/contrast-score.csv
prove atlas/contrast_score.t
```
