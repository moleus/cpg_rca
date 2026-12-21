# Can an exception identify an emitter outside the graph search?

[All 1,714 inputs](results/exception-headers.csv) · [Stage counts](results/header-bounds.csv) · [One example from Drill](reach-bounds.md#the-two-disconnected-cases)

The original 271 reports include 147 with a recognized exception header and 62 with an explicit cause. On the 60 strict reports the counts are 31 and 16. The recognition step needs no stack frame, log level or graph root. A recognized header alone gives no information about whether the exception came from a project method.

## How many misses can the extra channel address?

Start with every initialized Top 10 hit. Credit any remaining report that has even one edited method reachable by unbounded receiver-inclusive traversal. Now credit every remaining report with an eligible header, even if a matching Java statement does not exist. This deliberately optimistic bound applies to positive bonuses that require one of those two signals. It assumes the same initial scores and no loss of current hits.

| Condition | Earlier 153 | New 79 |
|---|---:|---:|
| Initialized hit or unbounded receiver path | 97 | 62 |
| Additional reports with an explicit cause | 8 | 4 |
| Upper bound with explicit causes | 105 | 66 |
| Additional reports with any eligible header, including causes | 29 | 8 |
| Upper bound with any eligible header | 126 | 70 |
| Hits needed | 123 | 64 |

A rule restricted to explicit causes cannot reach the target in the earlier group. The broader rule leaves very little room for imperfect localization. These are counts of opportunities. Neither column measures transfer of a new ranking. Both groups have been used for diagnosis.

## Reconstruct the observations

The [reader](atlas/ExceptionHeaders.pm) requires a qualified Java type ending in Exception, Error or Throwable and a nonempty first line of the message. It records a bare header, a thread header, an explicit cause or a suppressed exception separately. It ignores stack frames, inline log prefixes, unqualified names and later lines of multiline messages. It keeps internal whitespace, strips horizontal whitespace around the message and hashes the UTF-8 bytes with SHA-256. A digest makes exact comparison possible without republishing the text. Repeated occurrences are counted. The empty row for a report has count zero. Suppressed exceptions cannot trigger a promotion.

The [extractor](atlas/exception_headers.pl) checks each description against its previous digest. For intakes nine through fourteen it also verifies the pinned fields. It uses no source changes or target names. Jira descriptions can be edited. These records are observations in the available text, with no guarantee of a complete contemporaneous trace.

From the atlas directory, set W to the cache containing the original Jira pages and the six intake directories. The bounds and unit tests need only the repository.

```sh
prove atlas/exception_headers.t
perl atlas/exception_headers.pl "$W" | cmp - results/exception-headers.csv
perl atlas/header_bounds.pl | cmp - results/header-bounds.csv
```

## Next comparison on the same reports

Before scoring, fix two separate keys for a direct throw of a newly constructed exception. Require a string literal as the first argument and exact equality of its trimmed first-line digest. In the first comparison require the compiler-resolved qualified type. In the second allow a matching simple name when attribution is unavailable. Track unresolved and contradictory types separately. Ignore suppressed headers. Measure explicit causes separately from all eligible headers.

For each comparison place matching production methods first, preserving the existing initialized order and the full inventory within both groups. Count the worst position of every tie at ten. An empty match set leaves the order untouched. Report the number of matches per report, the number of matched edits, paired gains and losses and header coverage before consulting the answers. Keep all misses. DRILL-3245 motivated the hypothesis and is a positive control only. Matching an emitter cannot establish that it caused the incident.
