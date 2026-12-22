# When an outer method gets credit for a callback edit

Two Top 10 hits depend on credit for the enclosing method. The constructor in WAVE-333 contains 19 changed old lines and one insertion gap, all within apply. The single change attributed to prepare in ARROW-17785 is in close. The closer the edit ownership rule gets to the method that actually changed, the worse the observed result on these two reports.

[Source spans](results/enclosing.csv) · [120 original identities](whole/results/enclosing-ids.csv) · [Changes by method](results/enclosing-sensitivity-edits.csv) · [All denominators](results/enclosing-sensitivity.csv) · [Behavior review](nineteenth-review.md)

| Fixed sample | Reports | Published labels | Direct labels | Registered Top 10 | Agreement Top 10 |
|---|---:|---:|---:|---:|---:|
| Historical replay | 228 | 1,027 | 1,022 | 75 → 75 | 76 → 76 |
| Historical difficult subset | 145 | 650 | 647 | 39 → 39 | 38 → 38 |
| Intake 19, all sources including historical names | 70 | 141 | 138 | 14 → 12 | 13 → 11 |
| Intake 19, separate families | 45 | 88 | 86 | 12 → 10 | 11 → 9 |
| Intake 19, registered primary | 6 | 11 | 10 | 1 → 0 | 1 → 0 |

The [span audit](atlas/enclosing.pl) examined 1,200 edited declarations on 312 reports through intake 19. It found 19 outer spans in 16 reports. Eleven included a change outside any nested declaration. Eight had no change of their own. All eight occurred in the two panels above. The additional 14 reports from intakes 17 and 18 contributed no excluded labels. The [identity join](whole/enclosing_ids.py) matched all 120 labels in the affected reports to their published graph IDs. The [sensitivity check](atlas/enclosing_scores.pl) holds ranks, candidate order, project membership, distance strata and report eligibility fixed. It includes reports with no attributable edit in the 70-parent count as misses.

The registered rank changes from 9 to 14 for WAVE-333 and 9 to 2,571 for ARROW-17785. Agreement changes from 10 to 14 and 6 to 2,748. ARROW-17785 had an edit in a recognized frame and no qualifying remote scope, so it only affects the broader totals. CAUSEWAY-1600 retains a hit. For PIG-1591 the best registered rank changes from 459 to 3,689. The other four reports retain the same best registered rank.

For [future labeling](atlas/edit_owners.py), count an old line at any point in the inclusive declaration interval, or an insertion between consecutive lines inside it. Give the point to the smallest enclosing declarations by containment. Equal spans and incomparable spans can remain ambiguous. Keep the enclosing-only IDs for auditing. The [second reader](atlas/verify_remote.py) enumerates individual points independently. Line spans cannot resolve two statements on the same line, a method added in the fix, or which edit caused the incident. The historical evaluations stay unchanged.

```sh
ATLAS_MIRRORS="$W" prove atlas/enclosing.t atlas/enclosing_scores.t
python3 -Bm whole.enclosing_ids | cmp - whole/results/enclosing-ids.csv
python3 -Bm unittest atlas.test_edit_owners
```
