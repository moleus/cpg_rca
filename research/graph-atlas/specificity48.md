# Does the number of matching methods matter?

The [historical operation test](whole/CONSTRAINTS42.md) gave the same bonus for a fixed strength regardless of how many other methods had that strength. For example, the comparator expression in QPID-8130 marked 68 of 27,509 candidates, while the property rule in QPID-8344 marked 13,679 of 28,498. Giving every match priority helps the former and loses the latter. These outcomes motivated the experiment and preclude independent claims.

For each active report with N candidates, let C(l) be the number with strength at least l. A method of strength zero therefore has C(0) = N. Minimize the integer product (r + 5) C(l), using the previous worst rank r. This compares the fraction of alternatives that survive each strength threshold. It is a heuristic. There is no assumption of independence or calibrated probability. As a sensitivity, minimize (r + 5)² C(l), equivalent to attenuating the boost by its square root. Repeat both orders with the original rotated vectors. Preserve every candidate and take the last place in each tie. Inactive reports retain both prior orders. Report every outcome including losses.

Use only published anonymous vectors for the 21 triggered reports, checking SHA-256 for each prior order, signal and rotation. Verify the original method ranks and signal on every edited ID. No new sources, issue data or graph traversal. This analysis cannot detect a new symptom in any of the other 246 reports.

## Paired decisions

| Population | Prior | Previous symptom rule | Priority | Specific | Shift | Attenuated | Attenuated shift |
|---|---:|---:|---:|---:|---:|---:|---:|
| Historical difficult 145, distant | 44 | 47 | 46 | 47 | 45 | 46 | 45 |
| Separate difficult 101, distant | 32 | 34 | 33 | 34 | 33 | 33 | 33 |
| Historical difficult 145, registered | 39 | 40 | 39 | 40 | 39 | 39 | 40 |
| Separate difficult 101, registered | 29 | 30 | 29 | 30 | 29 | 29 | 30 |
| Historical 228, distant | 58 | 60 | 59 | 60 | 57 | 59 | 58 |
| Historical 228, registered | 75 | 75 | 73 | 74 | 72 | 75 | 75 |
| Intake 20, all 39, distant | 9 | 9 | 8 | 9 | 8 | 9 | 9 |
| Intake 20, all 39, registered | 13 | 13 | 12 | 13 | 12 | 13 | 13 |

In the difficult historical subset with the distant order, specificity gained four reports and lost one compared with the prior. It traded QPID-8344 for QPID-8130 compared with the earlier symptom rule. The latter moved from prior rank 644 to 4, while QPID-8344 fell from 4 to 79. Attenuation left both at 12. On all historical reports the registered order lost three and gained two with specificity. We keep the original orders. There is no evidence for a new independent improvement here.

[Per-report ranks](results/specificity48.csv) cover 4,716,733 candidates under two baseline orders. The 21 active reports have 354,437 candidates, checked against the anonymous vectors. Run `prove atlas/specificity48.t` from the atlas directory with Perl and xz. The [replay](atlas/specificity48.pl) counts all candidates at or above the highest scoring direct edit for each report. No contribution from a tie is split.

## Follow-up after seeing the trade

In QPID-8344 a large share of the project matched the property expression. Counting the higher levels separately gave very rare subgroups an additional advantage. We tried a common frequency for **all** marked methods while retaining the original strength gradient. This is post hoc. The cost is (r + 5) × C(1) × 2^(4 − l) for marked methods and (r + 5) × N × 16 for all others. The factor 16 keeps comparisons integral. The control reuses the same frequency and rotates the levels.

| Group | Prior | Common frequency | Rotated |
|---|---:|---:|---:|
| Historical difficult 145, distant | 44 | 48 | 45 |
| Separate difficult 101, distant | 32 | 35 | 33 |
| Historical difficult 145, registered | 39 | 41 | 40 |
| Separate difficult 101, registered | 29 | 31 | 30 |
| Historical 228, distant | 58 | 61 | 57 |
| Historical 228, registered | 75 | 76 | 74 |
| Intake 20, all 39, distant | 9 | 9 | 8 |
| Intake 20, all 39, registered | 13 | 13 | 12 |

On the distant order this moved QPID-8130 to 5 while keeping QPID-8344 at 7. The other difficult gains were SUREFIRE-1869, DRILL-2375 and EMPIREDB-59. The near loss on DRILL-6999 remains. Compared with the original symptom rule all additional difficult hits come from **one report used for design**. The disjoint subset is part of the same experiment. Changing the weighting of those seven symptoms alone cannot solve the many reports where all strengths are zero.
