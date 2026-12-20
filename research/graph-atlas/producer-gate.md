# Should the number of possible writers control their bonus?

[Policy](atlas/producer_gate.pl) · [Per-report ranks](results/producer-gate.csv) · [Original bonuses](atlas/project_rank.pl)

This is a retrospective test motivated by the three gains on the twelfth intake. All four outcomes had already been examined. Neither model selection nor this comparison changes any independent result.

The fixed store bonus rewards a path with adjacent store and load. The supply bonus additionally requires the path to start at an argument. Both operate only outside matched roles on production methods. Decide whether to use the whole list from its size alone. Test cutoffs in the table order, with the store rule first within each row. When a list is too large, keep the full initialized ranking. Every candidate remains in the pool. The denominator for rates includes all candidates in the union. Rank ties retain their published worst positions.

| Maximum producers receiving the bonus | Store, earlier 118 | Supply, earlier 118 | Store, latest 26 | Supply, latest 26 |
|---|---:|---:|---:|---:|
| Disabled | 34 | 34 | 8 | 8 |
| 10 | 34 | 34 | 9 | 9 |
| 100 | 34 | 33 | 9 | 9 |
| 1,000 | 31 | 29 | 10 | 10 |
| 0.1% | 34 | 33 | 8 | 8 |
| 1% | 33 | 31 | 10 | 10 |
| 10% | 30 | 29 | 10 | 11 |
| Unrestricted | 30 | 29 | 11 | 11 |

For each earlier project, exclude the entire repository and select the first policy with the most training hits. Prefer the unchanged prior in a tie. Use all 118 earlier reports to select one rule for the seven later projects. No outcomes from the latest 26 enter the selector.

* **33/118** in the project folds. Training without Falcon selects the store rule with at most 100 writers. FALCON-829 falls from 10 to 48. With Lens held out the selector keeps the prior, so it misses the compensating gain in LENS-342. The other project folds also retain the prior.
* **8/26** when the rule learned from all earlier projects is transferred. The unchanged prior wins on tie order. A ten-writer gate would gain CONTINUUM-1988. It excludes both Phoenix gains. PHOENIX-4960 has 2,609 eligible store paths and 1,795 argument paths, yet the changed method ranks 8 and 5 respectively.
* The two unrestricted rules improve all three latest cases. The earlier losses and absence of a consistent held-project gain make list size alone insufficient justification for adopting either rule.

Run `prove atlas/producer_gate.t` and `perl atlas/producer_gate.pl | cmp - results/producer-gate.csv` from graph-atlas. The replay verifies that an empty producer set leaves the rank unchanged and rejects any repository shared with the held group.
