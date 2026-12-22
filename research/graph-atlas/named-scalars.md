# Can logged values repair the missing paths?

The [Pig size example](variable-returns.md) suggests following a specific number back to a branch. Before adding a rule, we checked how often the required input exists. **Five of 228 historical reports have an explicit named value of -1. Only one of the five is a baseline miss.** That miss already has a consistent data path. On the 157 archive-disjoint reports, the only such example is already a hit.

The [reader](atlas/named_scalars.pl) checks the original Jira field fingerprint and accepted line count per report. It scans unquoted identifiers followed by an equals sign or colon and a delimited decimal integer, lowercase boolean or null. It counts repeated names and differing values even if the lines refer to separate requests. A match can come from unrelated text. This loose check is deliberately optimistic. It misses prose such as the position zero in PDFBOX-1595. No field names, raw observations or user values are stored in the [output](results/named-scalars.csv).

| Measure | Historical | Archive-disjoint |
|---|---:|---:|
| Reports | 228 | 157 |
| Accepted log lines | 1,951 | 1,420 |
| Lines with a match | 396 | 225 |
| Reports with a match | 69 | 47 |
| Same name repeated | 30 | 17 |
| Same name with different values | 15 | 10 |
| At least one -1 | 5 | 1 |
| At least one zero | 12 | 8 |
| Any other integer | 53 | 35 |
| Boolean | 10 | 7 |
| Null | 14 | 12 |

## Limits for rules with a fallback

Assume a rule leaves the registered order unchanged outside its trigger and an oracle solves every triggered report without losing a hit. For the last two rows also allow that oracle to solve every report with a return-consistent receiver path. Each cell is a union of report IDs. None is a measured gain.

| Evidence allowed in addition to the baseline | Historical | Archive-disjoint |
|---|---:|---:|
| Named -1 | 76 | 53 |
| Named -1, zero, boolean or null | 95 | 67 |
| Any named scalar | 120 | 85 |
| Named -1 or consistent path | 139 | 87 |
| Any named scalar or consistent path | 166 | 109 |
| Required at 80% | 183 | 126 |

This makes named values useful for explaining individual decisions. Even perfectly exploiting the observed fields alongside this path channel would leave the target out of reach. Any trial of runtime instrumentation should measure newly observed branch outcomes and invocation identities on the missed reports, separately from the cases already covered by the logs.

Run `prove atlas/named_scalars.t` for the table joins. With cached Jira pages under each intake's jira directory, set ARCHIVE_INPUTS to their common parent and run the same command to reproduce all counts with jq and Perl.
