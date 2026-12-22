# Can PathMass put a distant method in the first ten?

**On 228 historical reports the half-weight bonus can reach at most 159 hits, even if the new signal identifies the right edit perfectly.** Requiring a call path, as the agreement score does, reduces this bound to 154. The target needs 183. On the 157 reports without archive overlap the corresponding bounds are 117 and 112, with 126 required. These are limits on this scoring formula on these inputs. The [nineteenth trial](nineteenth-inputs.md) keeps the original formula.

[Per-report bounds](results/bonus-ceiling.csv) · [Reader](atlas/bonus_ceiling.pl) · [Independent arithmetic checks](atlas/bonus_ceiling.t) · [PathMass policy](whole/path_mass.py) · [Original ranks](whole/results/line-transfer/edits.csv) · [Cutoff ties](whole/results/line-transfer/receipts.csv)

## Why a perfect signal can lose

Let r be the best worst-tie rank of any edit before promotion. Let t be the last rank in the tie containing position ten. Ten candidates start with at least 1/(10+t) and no candidate loses score. The best possible evidence bonus with weight w is w/11. This holds for the geometric mean too. Even allowing every edited method to take first place in every channel at the same time, a miss can turn into a hit only if

    1/(10+r) + w/11 >= 1/(10+t)

Equality is credited in this upper bound. An exact tie with ten competitors would actually miss. With t equal to ten and w equal to one half, even this generous rule excludes ranks beyond 210. If the best signal has rank five in both channels, the corresponding limit is 50. A baseline cutoff tie crosses ten only once in the 476 inputs, at rank eleven for SYNAPSE-887 in the registered order. The calculation uses its actual tie size.

A positive agreement bonus also needs a call walk in the [unbounded source call graph](whole/Extra.java) from an observed method. The [walk](whole/PathMass.java) uses the same roots, directions and excluded edge types. A seed has role bits set, so it cannot receive a bonus. A method without a matching source declaration gets no credit. For a missed report we optimistically let any reachable edit use the best rank among *all* its edits. Different methods may provide the rank and the path. This can only inflate the bound. There is no assumption that a mixed walk describes a feasible execution.

| Panel and starting order | Reports | Observed initial hits | Weight 0.25 | Weight 0.5 | Weight 0.5 plus call requirement | Unlimited bonus with call requirement |
|---|---:|---:|---:|---:|---:|---:|
| History, registered | 228 | 75 | 100 | 159 | 154 | 212 |
| History, initialized | 228 | 63 | 90 | 144 | 139 | 211 |
| No archive overlap, registered | 157 | 53 | 72 | 117 | 112 | 144 |
| No archive overlap, initialized | 157 | 47 | 64 | 105 | 101 | 144 |
| Development, registered | 10 | 4 | 6 | 8 | 8 | 10 |

The last four columns are optimistic counts. Raising the weight removes a mathematical restriction while exposing existing hits to displacement. It supplies no evidence that the extra signal identifies the correct method. With the original half weight, limiting a hypothetical signal to second, fifth or tenth place leaves bounds of 138, 117 or 101 on the 228. An alternative ranking needs a way for a candidate far down the original order to compete directly.

## Replay

The input has one row per edit and starting order, with report-level checks of the best rank and original tie receipts. No new graph build is required.

```sh
set -eo pipefail
perl atlas/bonus_ceiling.pl | cmp - results/bonus-ceiling.csv
prove atlas/bonus_ceiling.t
```
