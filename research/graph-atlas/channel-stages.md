# At what stage can a whole signal disappear?

The [sealed model outputs](https://github.com/moleus/cpg_rca/commit/f5a55a8efc744167751ef195e270396023535c8d) allow this audit before the label join. A channel can have no observation, reach no method, reach methods only outside the eligibility mask, or reach eligible methods but give every one of them zero credit. A positive result in this table means that at least one eligible method can receive a bonus. The method may be unrelated to the fix.

| Channel | Reports | With seed | Reaches a method | Reaches an eligible method | Positive credit on an eligible method | Some eligible paths have zero credit while others survive |
|---|---:|---:|---:|---:|---:|---:|
| Exact line | 228 | 221 | 221 | 205 | 205 | 160 |
| Wide data | 228 | 222 | 222 | 208 | 208 | 169 |
| Calls | 228 | 228 | 228 | 227 | 227 | 38 |
| Disjoint, exact line | 157 | 151 | 151 | 140 | 140 | 100 |
| Disjoint, wide data | 157 | 152 | 152 | 142 | 142 | 107 |
| Disjoint, calls | 157 | 157 | 157 | 156 | 156 | 32 |

The exact input is missing for seven reports. In another 16, all reached methods are roots or outside the declared production subset. The methods stay in the ranked pool. For example, JSPWIKI-1171 has one exact-channel owner with nonzero credit and zero eligible owners. No channel lost its last eligible method between reach and positive credit.

Individual methods still lose credit. Across the 228 reports the exact channel reaches 479,915 eligible method occurrences and assigns positive credit to 148,589. The [stage table](results/channel-stages.csv) cannot by itself separate a truncated walk from rounding or tell which lost methods were relevant.

The [reader](atlas/channel_stages.pl) uses column names. A first manual reading confused the sum of quantized units with the count of eligible owners, leading to an incorrect attribution to rounding. The [regression test](atlas/channel_stages.t) checks a specific counterexample, the stage partitions and the project split. Recheck the same invariants for future versions of the channel producer.

```sh
set -eo pipefail
perl atlas/channel_stages.pl | cmp - results/channel-stages.csv
prove atlas/channel_stages.t
```
