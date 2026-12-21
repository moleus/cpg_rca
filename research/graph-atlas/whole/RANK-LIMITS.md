# What can reweighting the same signals recover?

This diagnostic uses complete candidate pools on the 79 development reports and, only after the locked evaluation, the fifteenth primary reports. It leaves the registered result unchanged. No issue-specific limit or candidate cut is used.

For each edited method count every method, including itself, whose measurements are at least as favorable in **every** component. Any monotone scoring function of those components must give all these methods at least the edited method's score. With pessimistic ties their count is a lower bound on its rank. The minimum over edited methods is a bound for the report. With no mapped edit count the report as a miss. If the bound exceeds ten, no reweighting within this family can rescue the report. If the bound is at most ten, a rule chosen *after seeing that edit* could put the upper set containing it first. This makes the bound sharp for an individual report. It gives no universal rule or achievable accuracy across reports.

Use three nested measurements.

* Core uses the three scores underlying [fusion](TRANSFER.md).
* Seven uses all seven component scores. Fusion adds no independent direction because it is monotone in three of them.
* Wider also gives preference to production, previous retrieval, absence from the observed roots, positive reciprocal distances in the six full graph channels, stored, supplied and literal indicators, and each of the five raw body signals.

Separately count candidates exactly equal on the given vector. With no other evidence, even nonmonotone functions must tie those items. Both bounds concern only the specified measurements and tie rule. Source context, a new observation, an identifier tie-break or a nonmonotone model may change the result.

## Scoring checks

Recompute every score and order digest against the exports. Keep every edited key with an unambiguous method. Evaluate three exploratory rules without changing weights or reading labels in the scoring function. Consensus sums reciprocal ranks with offset ten for the seven scores. Second uses the second best of those seven ranks, requiring two sources of support. Agreement adds evidence to fusion only for production methods outside the roots. Sum reciprocal ranks with offset ten for positive body channels among those methods and multiply by the inverse of the shortest positive unrestricted value or receiver distance. With no path the bonus is zero. Every rule retains all methods and uses the last position of each tie.

From the whole directory with the [existing cache](BODY-SIGNAL.md) and sealed results, run

```sh
python3 -Bm unittest test_rank_limits &&
python3 -B rank_limits.py fourteenth "$BODY_CACHE" results/limits &&
python3 -B rank_limits.py fifteenth "$BODY_CACHE" results/limits
```
