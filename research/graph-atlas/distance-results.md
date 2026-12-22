# Prioritizing distant producers

The [registered preference](distance-plan.md) improved worst-tie Top 10 on the 145 historical reports with no edited method within two mixed call steps. It found **44/145** versus **39/145**. The target needs **116**. On the full panel, it displaced 23 hits and gained six. We retain the original registered ranking as the general comparator.

[Rank receipts before joining edits](https://github.com/moleus/cpg_rca/commit/5c7e75d7971464ba6b6438700c327a74a4062da2) · [Evaluation](https://github.com/moleus/cpg_rca/commit/de4249aa74bbc552607b118ecf49365e072c9c17) · [Every arm and stratum](results/distance-summary.csv) · [Report pairs](results/distance-paired.csv)

| Evaluation group | Reports | Required | Base | Distant first | Gained | Lost |
|---|---:|---:|---:|---:|---:|---:|
| Nearest edit 3 or more steps away | 123 | 99 | 33 | 38 | 5 | 0 |
| No mixed call path to an edit | 22 | 18 | 6 | 6 | 0 | 0 |
| Both difficult groups | 145 | 116 | 39 | 44 | 5 | 0 |
| Difficult outside archive projects | 101 | 81 | 29 | 32 | 3 | 0 |
| Nearest edit 1 or 2 steps away | 83 | 67 | 36 | 14 | 1 | 23 |
| Full historical panel | 228 | 183 | 75 | 58 | 6 | 23 |
| Outside archive projects | 157 | 126 | 53 | 42 | 4 | 15 |

The five gains were FALCON-829 (11 to 10), ROL-1916 (11 to 9), CONTINUUM-1988 (14 to 8), DRILL-7440 (15 to 7) and PIG-5019 (13 to 5). An exact two-sided project sign flip gives 0.0625 on all difficult reports and 0.25 outside the archive. The gains were confined to connected cases. On the initialized baseline the difficult count moved from 33 to 36. Historical selection by target distance favors this intervention. At prediction time we cannot know which group contains the answer.

## Competing explanations

For the registered baseline on 145 reports, an eligibility preference alone retains 39 hits. Shuffling the preference within eligible methods gives 36. Protecting the first five ranks gives 40. Interleaving distance bands gives 34. Prioritizing only connected distant methods gives 39 with six gains and six losses. Putting disconnected methods first gives 12. Giving extra priority within the distant group to data paths or stored paths gives 29 each, and a stored argument gives 35. These results rule out a blanket promotion of every method with a write. The distinctiveness variants give 36, 38 and 37. The test for shuffled eligibility initially expected the wrong rank at seed 2. A [full permutation check](https://github.com/moleus/cpg_rca/commit/71836229b4facf42e585985e86e2caa4f6f05d1a) replaced that assertion before sealing. The formulas stayed fixed.

Even with hindsight, choosing between the baseline and the new preference per report would cover 81/228. [Choosing among every prior order and these 28 vectors](results/distance-frontier.csv), including control orders, covers at most 99/228, 51/145 and 38/101 at ten. Those are upper bounds for selecting whole existing lists. They do not bound an algorithm that produces new orders.

## Which candidates are indistinguishable?

A score computed solely from a row's recorded profile assigns equal scores to equal rows. Under worst-rank ties, each member therefore ranks at least as far down as the size of its group. Counting a report if any label has group size at most ten gives the following optimistic limits.

| Profile | Historical 228 | Difficult 145 | Difficult outside archive 101 |
|---|---:|---:|---:|
| Declaration and production flags, root role, mixed distance | 3 | 2 | 2 |
| Add six data distances | 114 | 50 | 30 |
| Add three storage and transfer flags | 115 | 50 | 30 |
| Add ten prior-view fields | 117 | 50 | 30 |
| Then add length in lines | 203 | 120 | 82 |
| Then add file identity | 227 | 144 | 100 |
| Two graph views plus registered rank | 228 | 145 | 101 |

Length and path identity separate many candidates without demonstrating which one caused the failure. No limit in this table applies to all graphs. For example, two methods with equal path lengths can touch different fields, have different callers or receive different runtime values.

```sh
perl atlas/distance_summary.pl | cmp - results/distance-summary.csv
perl atlas/distance_frontier.pl | cmp - results/distance-frontier.csv
perl atlas/distance_frontier.pl details | cmp - results/distance-paired.csv
```
