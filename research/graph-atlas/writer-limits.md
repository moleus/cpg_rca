# Which distant edits would even a perfect choice of writers find?

On 145 difficult historical reports, **107** have either a hit in one of seven orders, a writer signal on any edited method, or an edited method reachable in the tested receiver projection. The threshold is **116**. This gives credit for every qualifying signal after seeing the answers. Real scores reach 44 at best. The gap constrains this particular evidence and use of it. It does not bound approaches using new inputs, other paths or demotion of competitors.

[Per report](results/writer-opportunities.csv) · [Groups and paired changes](results/writer-limits.csv) · [Computation](atlas/writer_opportunities.pl) · [Checks](atlas/writer_opportunities.t)

## Scope of the bound

Use the [published historical edits](whole/results/state-replay) for waves nine through sixteen and, separately, the preceding 39-report comparison. Preserve the label and split conventions of those replays. Historical labels include edits not known to be causal. Historical separate means the repository split in the original transfer study. These reports have already informed development.

An edited candidate counts as marked if it has strictly positive rounded writer credit. This includes textual matches and does not establish a write to the same runtime object. The stored receiver distance comes from `deep_receiver`, which has no depth limit. The earlier description incorrectly said 24 edges. The [paired depth audit](flow43.md) verifies both definitions against every report. An unresolved read, an unmodeled receiver or a different producer could change the reachable set. Count each report once, even when both channels reach different edits.

| Cases | Receiver alone | Writer alone | Both channels | Same edit in both | Neither |
|---|---:|---:|---:|---:|---:|
| 145 historical difficult | 20 | 36 | 38 | 36 | 51 |
| 101 historical separate difficult | 12 | 31 | 20 | 18 | 38 |
| 39 later reports | 9 | 9 | 7 | 5 | 14 |

The same-edit column is a subset of both channels. A pure bonus on marked candidates can never improve an unmarked candidate's pessimistic rank. All competitors tied or above it remain tied or above. Thus, for the fixed qualified order, count a possible hit only if the order already hits or an edit is marked. Apply the same rule to the receiver mask or their union. The final column below allows choosing any of the seven orders first, including the control. It then grants perfect identification under either mask.

| Cases | Needed | Best single order | Pick any list per case | Qualified + writer | Qualified + receiver | Qualified + either | Any list + either |
|---|---:|---:|---:|---:|---:|---:|---:|
| 145 historical difficult | 116 | 44 | 45 | 87 | 86 | 106 | 107 |
| 101 historical separate difficult | 81 | 32 | 33 | 60 | 55 | 71 | 71 |
| 39 later reports | 32 | 13 | 13 | 20 | 22 | 27 | 27 |
| 3 later separate difficult | 3 | 1 | 1 | 3 | 1 | 3 | 3 |

## Why the number of matches is insufficient

The 145 historical reports contain 1,985,920 candidates. The matcher credits 256,547 of them across 23,972,876 matching reader and writer pairs. It credits 235 of 650 edits. Under uniform draws of ten distinct candidates per report the estimated expected hit count is 1.28 across the full pools and 3.06 when sampling marked writers only. The latter abstains on an empty set. These control for the size of each pool. For pool size N, m edited members and k equal to the smaller of N and ten, the probability of missing all edits is the product of (N − m − j)/(N − j) for j from zero to k − 1, or zero when k exceeds N − m.

On the same cases the registered order scored 39. The distance bonus in soft gained three and lost none. The qualified class bonus then gained one and lost five. Adding writer credit gained two and lost two. The shifted control rotates by half the pool and scored 39. The two writer gains restore previous hits in PIG-174 and PIG-2122. Both have other evidence. The two losses involve marked edits.

* [ROL-1916](eleventh-reviews.csv) involves choosing the persistence configuration. Method 2318 has 177 matches and a receiver path of length 20. It drops from tenth to eleventh while 1,887 of the 6,584 candidates receive credit.
* [CONTINUUM-1105](twelfth-reviews.csv) changes how notifier entries are collected. Both edits receive credit. Method 617 has 435 matches and drops from tenth to twelfth. There are 515 marked candidates in a pool of 2,195.
* In the later 39 reports both losses already occur when adding the distance bonus. GUACAMOLE-1146 moves from 6 to 12 and then 13. GUACAMOLE-67 moves from 4 to 11 and then 12. The writer adjustment alone changes no Top-10 outcome there.

Among the 38 historical difficult reports outside the most generous union, 12 have a conversion label, six a lifetime label and six a check label. Examples include escaping braces in NUTCH-2386, encoding spaces in SUREFIRE-1869, normalizing whitespace in SUREFIRE-2063 and handling partial buffer reads in DRILL-1948. An isolated transformation can fail without a matching property name or an observed call path. The next comparison needs to test such evidence separately from boosting writers. Mechanism tags and the changes themselves are retrospective evidence only.

Run `prove atlas/writer_opportunities.t` from the atlas directory. For a fresh export, pass an existing empty output directory to `perl atlas/writer_opportunities.pl`.
