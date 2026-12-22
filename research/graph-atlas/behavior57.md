# Which changed methods affected behavior?

The registered order hit a directly edited method on 6 of the 18 recent difficult reports. On five of those reports a hit changed the relevant behavior. The sixth, EAGLE-491, corrects spelling in a method ranked fifth. Its constructor ranks 16th under the registered order. The earlier initialization alone put it 18th. The receiver path goes to the spelling edit.

The [18 rows](results/behavior57.csv) retain every report and the original hits. Of 39 direct edits, 19 have a behavior judgment in 14 reports. Of the 16 reviewed reports, SLIDER-1236 has only a logging change in Java and TRAFODION-5 only a spelling change there. Two reports stay unassessed. Rank zero means no assessed behavioral target. Five hits on 14 reports with such a target is a secondary diagnostic. Five confirmed hits on 18 is a lower bound. Neither replaces the original metric.

## What a perfect path selector could add

| Allowed information for this retrospective ceiling | Reports covered | Newly possible |
|---|---:|---|
| Registered Top-10, assessed behavioral edits | 5 | ACE-307, FOP-3129, HAWQ-1215, SENTRY-169, STRATOS-362 |
| Keep these and select any reachable behavioral edit, unlimited depth | 8 | EAGLE-851 at depth 6, SLIDER-905 at 10, STRATOS-849 at 41 |
| Also allow the two case-specific clues | 10 | STRATOS-956 interface, EAGLE-471 exception producer |

Eight reports have a receiver-inclusive route to some direct edit. Six have one to an assessed behavioral edit. Only FOP-3129, HAWQ-1215 and STRATOS-362 have a route and a registered hit on the same behavioral method. SENTRY-169 has a hit without either a call route or a receiver route. A path requirement would remove it.

The last row accepts [an interface match that reaches the first ten](whole/BINDING50.md) or [a selected producer in a group of at most ten](whole/results/origins51/edits.csv). The producer experiment gives a shortlist, without a new full ranking. These are optimistic unions assuming perfect choice and zero displacement. They apply only to these recorded signals. Even the union leaves EAGLE-491, GUACAMOLE-942, SENTRY-1265 and TUSCANY-1939 uncovered. Their nearest mixed call distances are 6, 6, 7 and 7 respectively. Mixed paths may traverse a common caller and cannot establish causation. The 80% thresholds are 12 hits on 14 and 15 on 18.

## Moving the observation point

The two extra clues above do not exhaust the graph. The [EAGLE-491 line audit](results/seventeenth-lines.csv) starts at the enhanced for loop. It finds constructor 1189 at distance two and the narrow line rule ranks it first. Normal frame roots start at explicit calls and throws. The implicit iteration is missing from those roots. In [TUSCANY-1939](eighteenth-review.md) the broader frame projection reaches method 8008 at distance 21. In [SENTRY-1265](whole/results/twentyfirst/all-audit.csv) each of the two raw projections reaches one of three direct edits. Those counts alone cannot distinguish the policy change from the supporting diagnostics. In [GUACAMOLE-942](whole/results/twentieth/all-audit.csv) there are no observed frame lines. The patch checks for an empty set after collecting identifiers from a live view. A call to an external consumer can fail on the empty set without a modeled return path from the failure.

## Recheck the decisions

Reuse [17](seventeenth-review.md), [18](eighteenth-review.md) and [19](nineteenth-review.md). Join [13 new decisions](results/roles57.csv) by wave, report, ID and [pre-fix coordinate](whole/results/roles57/methods.csv). Count an edit that substantively changes the affected behavior, excluding spelling, logging, formatting and support changes. STRATOS-849 changes property copying but its causal effect on the count remains uncertain. A patch alone cannot prove that a method caused an observed failure. These manual judgments followed disclosure and never enter ranking.

The seven source diffs are [GUACAMOLE-942](https://github.com/apache/guacamole-client/commit/0bddff8bad958aac116eb82e460362bfa117ac9e), [HAWQ-1215](https://github.com/apache/hawq/commit/3b15739a009601049f7343131abe889b204b4d62), [SENTRY-1265](https://github.com/apache/sentry/commit/c29f19bda26dfdffc5cc37862c12caddcc1c68ad), [SENTRY-169](https://github.com/apache/sentry/commit/d40e5c4fb9a50e2d4f58cde82636c993ff468348), [STRATOS-956](https://github.com/apache/stratos/commit/37bfda451e73a746e167a17249a84d2a5f526b4d), [STRATOS-849](https://github.com/apache/stratos/commit/1c1e9ad7c5f50ee60e17c9c0769c4c6972fa04f4), [STRATOS-362](https://github.com/apache/stratos/commit/891355731f9b0262aeadfb983fbd33e08cdf8c6a).

Run `prove atlas/roles57.t` for alignment, route and denominator checks. Run `perl atlas/roles57.pl | cmp - results/behavior57.csv` for the table.
