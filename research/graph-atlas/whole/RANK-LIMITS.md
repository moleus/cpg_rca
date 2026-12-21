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

## Results after the locked comparison

[Checked totals](../results/rank-limits.csv) · [79 reports](results/limits/fourteenth-limits.csv) · [Eight reports](results/limits/fifteenth-limits.csv) · [Verifier](../atlas/check_rank_limits.pl)

Both replays verified 696 score vectors and their candidate orders against the archived receipts. They agreed byte for byte. The independent table check verifies target counts per report, the nesting of the bounds, the best of seven input ranks and the gains and losses. From the atlas directory use `perl atlas/check_rank_limits.pl > "$W/limits.csv" && cmp results/rank-limits.csv "$W/limits.csv"`.

| Observed Top 10 outcome | Intake 14, development | Intake 15, after scoring |
| --- | ---: | ---: |
| Goal | 64/79 | 7/8 |
| Fusion | 25/79 | 1/8 |
| Consensus | 24/79 | 1/8 |
| Second | 22/79 | 1/8 |
| Agreement | 24/79 | 1/8 |

On intake 14 consensus gained one and lost two relative to fusion. Second gained one and lost four. Agreement lost one with no gains. On intake 15 all three kept the OODT-7 hit and missed the other seven cases.

| Diagnostic upper count, with hindsight per report | Intake 14 | Intake 15 |
| --- | ---: | ---: |
| Select the best of seven rankings | 31 | 2 |
| Any monotone rule of the core three scores | 32 | 2 |
| Any monotone rule of all seven scores | 32 | 2 |
| Any monotone rule of the wider vector | 54 | 6 |
| Only exact ties block selection, wider vector | 79 | 8 |

**Reweighting in these fixed directions cannot reach the requested count.** Even outside the recognized stack files, the wider bound gives 48/73 and 4/6, below the required 59 and 5. All 25 exclusions in intake 14 are in that outside group. The result does not establish a limit for other features or models that condition a feature's direction on the incident. Exact equality of all features by itself never excludes every edit in a report here.

On intake 15 the two wider exclusions are OODT-427 and PLC4X-163. Even the best target has at least 28 and 1,068 entries respectively at least as favorable in every measured direction, including the target itself. CELEBORN-1424 is just feasible at ten. The prior can already identify CELEBORN-2248, yet fusion loses it. The [manual review](../fifteenth-review.md) separates missing evidence from this loss of rank. The registered comparison remains [1/8](FIFTEENTH.md).
