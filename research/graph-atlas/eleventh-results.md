# None of 95 methods selected via test calls matched an edit

**11 of 45 off-stack incidents reached Top-10** with the [predeclared score](project-witness.md), about 24.4% observed recall. The target was 36. Initialization alone got exactly the same 11. The bonus worsened nine best edited-method ranks, each outside the first ten. It improved none. See the [paired ranks](whole/results/eleventh/witness.csv) and [cloud replay](whole/ELEVENTH.md).

## Where the losses occur

The [input audit](eleventh-inputs.md) covers 313 distinct parents from ten repositories. The [eligibility and stage table](whole/results/eleventh/eleventh-gate.csv) fixes the 45 difficult reports from eight repositories. At least one edited method has to reach the first ten, counting the worst rank in a tie. Patch membership does not prove causal responsibility.

| Stage on the 45 reports | Direct measurement |
|---|---:|
| Java file occurrences in complete parents | 89,952 |
| Declared methods in ranking pools | 827,814 |
| Edited methods retrieved by the older candidate generator | 77 of 171 |
| Edited methods with a file, declaration and rank | 171 of 171 at each stage |
| Edited methods with an expression node | 166 of 171 |
| Reports with a value path after extending the observed roots | 12 |
| Including receiver state within 24 edges | 14 |
| Including receiver state without a depth limit | 17 |
| Connected by calls in either direction | 38 |
| Still containing any edit after the hard filter | 12 |
| Hard-filter Top-10 hits | 5 |

Reachability rows use separate projections of the same graph. A call in the opposite direction cannot demonstrate that the value traveled to the observation. The filter removes every edited method from seven previously successful reports. It adds one hit, ROL-1916, moving from 26 to 4. Even an oracle that could retain every initial hit and correctly promote every receiver-reachable miss without a depth limit reaches only 24 of 45.

## Which signal failed?

In these 45 reports the observer saw 88,132 test method occurrences and 207,165 resolved test-to-production pairs summed across parents. Its 95 selected production methods in 40 reports include zero edits. Forcing all selections to the front still gives 11 hits. The [rotated control](whole/results/eleventh/witness-summary.csv) also selects zero edits. Direct matching against production selects two edits, both in QPID-5372, already a hit. Unselected callees were not individually scored for label coverage, so this cannot establish that the tests never called the affected methods.

| Project | Reports | Edited methods | Previously retrieved | Any receiver path, unlimited | Test bonus hits |
|---|---:|---:|---:|---:|---:|
| Directory Server | 2 | 6 | 6 | 1 | 1 |
| Knox | 1 | 8 | 5 | 0 | 0 |
| ManifoldCF | 4 | 9 | 3 | 3 | 0 |
| Qpid Broker-J | 23 | 104 | 44 | 9 | 8 |
| Roller | 2 | 4 | 4 | 1 | 1 |
| Surefire | 5 | 7 | 4 | 1 | 0 |
| Synapse | 5 | 28 | 9 | 2 | 1 |
| Usergrid | 3 | 5 | 2 | 0 | 0 |

Without Qpid the score is 3/22. Excluding repeated symptoms gives 10/43. Requiring all edits to fall outside the wider set of frame files leaves 8/37. These are overlapping checks. The [incident reviews](eleventh-review.md) distinguish an incorrect buffer position from a failed decoder and a comparator overflow from file rollover. The examples informed later diagnostics and cannot serve as held-out validations of those changes.

The [ninth](ninth-results.md), [tenth](tenth-results.md) and current predeclared decisions each produced 11 hits, on 32, 41 and 45 reports respectively. Their sum of 33/118 describes three different protocols. Using the same initialization retrospectively gives 34/118. The [pooled stage audit](project-stages.md) records the gaps and preserves the misses.
