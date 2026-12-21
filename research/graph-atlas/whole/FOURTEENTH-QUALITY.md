# What does a missing log mean?

This supplemental analysis separates absence in the released data, loss in the text extractor and loss in the graph input. None of these measures is the fraction of all original application events captured. Estimating that fraction requires an independent event inventory or paired capture at the emitting application.

## Operational evidence in a different benchmark

Use the [pinned quality audit](https://github.com/moleus/cpg_rca/tree/61aee5224dc357846c9017a79742b81e2ff782aa/research/rca-evidence/quality) of the RCAEval fault injections. Its authors compared the released CSVs and their Parquet copy. We rechecked all 360 file and incident summaries against their pinned digests. The 359 files contain 49,652,771 rows. Row counts, times, services and nonempty bodies agree. The only body differences are 139,290 conversions of empty text to null. Agreement between copies cannot establish that the source exporter recorded every event.

Use five minutes on each side of the injection. In 29 of 360 runs the injected service has zero entries. One entire file is missing. Among 239 runs with the paired channels available, 225 have target spans on both sides. **28 of those 225** have no log from the target on either side. The denominator matters. The 28 cases constitute 11.7% of all 239 paired runs and 12.4% of the 225 with activity on both sides. Application silence, sampling, filtering and export failures remain possible. A span need not generate a log.

[Service totals](results/fourteenth/silence-services.csv) · [Scenario counts](results/fourteenth/silence-scenarios.csv) · [Exact tests](results/fourteenth/silence-tests.csv)

### Are absences concentrated?

Use the balanced RE2 design. Count each service and fault combination once across its three runs. Exclude one Train Ticket scenario with only two available files from this calculation, keeping the missing run in coverage totals. Mark a scenario if any repetition has zero target entries. The statistic counts unordered pairs of marked scenarios that share a service. Under the exploratory null, assignments of marked scenarios to eligible services are exchangeable within a fault type, independently across fault types. We enumerate these assignments while preserving the number marked per fault. This avoids treating repetitions as independent. It does not account for unobserved dependence between different fault types.

| System | Complete scenarios | Marked | Same-service pairs | Upper tail |
|---|---:|---:|---:|---:|
| Online Boutique | 30 | 6 | 10 | 20 / 6,250 = 0.0032 |
| Sock Shop | 30 | 0 | 0 | 1 |
| Train Ticket | 29 | 6 | 15 | 4 / 12,500 = 0.00032 |

Five of six marked Online Boutique scenarios involve productcatalogservice. All six marked Train Ticket scenarios involve ts-train-service. Requiring all three repetitions to be silent leaves five and two scenarios respectively, with upper tails 0.0016 and 0.20. The Train Ticket result therefore depends on the definition. These are exploratory checks motivated by the service totals. No multiplicity correction was used. A uniform random record deletion model omits this service structure.

### Controlled loss and attribution

Keeping only the first line of each message with the same stack detector reduced the log baseline from 82 to 67 first places over 360 runs. The [paired analysis](https://github.com/moleus/cpg_rca/blob/61aee5224dc357846c9017a79742b81e2ff782aa/research/rca-evidence/quality/rpc/paired.csv) found one gain and 16 losses. The clustered 95% interval for the change was −7.24 to −1.39 percentage points. Removing the original 30 RE3 Online Boutique runs leaves 64 to 62 on 330, so the aggregate sensitivity is not universal.

Across the 120 Online Boutique runs, scope plus logs goes from 41 to 38, a dictionary of RPC names plus logs from 39 to 36 and logs alone from 30 to 17. The apparent advantage over logs increases with truncation. The two-hit margin over RPC names stays the same. In the original 30 runs all target ranks for the dictionary and scope matched. This comparison cannot isolate a benefit from graph structure.

To reproduce the new concentration tests from the graph-atlas directory, point RPC at the pinned quality/rpc directory and run

```sh
python -B whole/fourteenth_silence.py "$RPC" whole/results/fourteenth
```

## The 466 new Jira reports

[Per-report observations](results/fourteenth/observations.csv) · [Groups](results/fourteenth/observation-groups.csv) · [Paired changes](results/fourteenth/retention.csv)

These reports were selected for recognized log evidence and a linked fix. They are descriptions written by reporters. There is no paired full application log, exporter configuration, same-request guarantee, or reliable record of omitted events. We can reproduce the description hashes and the exact reduction from the available text to method candidates.

The recognized lines total 3,529. Exactly 180 reports have only one. The 2,000-character rule cuts zero lines. The stack recognizer sees 7,387 frame occurrences in 244 descriptions. It finds at least one source method in 230. The separate HTML-decoded position extractor recognizes positions in 248 reports. It accepts a wider syntax. Positions, occurrences, unique source methods and true invocations are distinct quantities.

In 213 reports the logger matcher finds a method. In 145 it finds none and the stack matcher also finds none. That gap affects 81/156 Maven reports, 16/130 Drill reports and 43/126 Pig reports. The primary condition already requires a mapped logger, so coverage on that subset cannot estimate coverage on unseen incidents.

### Remove available text and rerun the matchers

Use the original parent source index and method matchers. Reproduce every original ordered root list first. Keep either the first recognized log record or the first 64, 128 or 512 characters of every recognized record and reapply the line rule. Separately keep just the first 1, 5 or 10 recognized frame occurrences. These interventions measure whether any matched method remains. They do not measure localization accuracy or the probability that a real exporter performs that transformation.

| Signal and intervention | Before | After | Lost / gained | Change in points | 95% project bootstrap |
|---|---:|---:|---:|---:|---:|
| Logger, first recognized line | 213 | 151 | 62 / 0 | −13.30 | −18.89 to −10.90 |
| Logger, 64 characters | 213 | 52 | 161 / 0 | −34.55 | −47.18 to −10.97 |
| Logger, 128 characters | 213 | 133 | 80 / 0 | −17.17 | −30.14 to −2.67 |
| Logger, 512 characters | 213 | 213 | 0 / 0 | 0 | 0 to 0 |
| Stack, first frame | 230 | 138 | 92 / 0 | −19.74 | −24.58 to −14.83 |
| Stack, first five frames | 230 | 196 | 34 / 0 | −7.30 | −11.00 to −4.21 |
| Stack, first ten frames | 230 | 206 | 24 / 0 | −5.15 | −9.32 to −2.44 |

Use 20,000 draws of 18 repositories with replacement, recomputing the case-weighted difference each time. The exact two-sided sign-flip p for the first recognized log is 0.000061 across projects, with losses in 15 and no changes in three. The first frame gives the same sign count. Deleting evidence is largely monotone by construction. The size of the losses is more informative than testing a zero effect. These exploratory intervals assume independent repositories and do not adjust for the related Maven projects. The linked table includes a non-Maven sensitivity analysis.

Among the 79 frozen primary reports, keeping one recognized log leaves 55 with a matched logger. Even the conditions defining this evaluation group are sensitive to missing text. We keep all 79 in the actual evaluation.

The limited graph input takes six logger methods and ten stack methods after matching. That removes 38 logger matches in seven reports and 1,306 stack matches in 127. Cutting raw frames before matching is a different intervention. The all-roots view also passes raw positions, so its score difference cannot be attributed to removing one particular limit.

From the graph-atlas directory after preparing the pre-fix source index and roots, reproduce this audit with the same environment as [the main run](FOURTEENTH.md).

```sh
python -Bm atlas.fourteenth_observations "$W"
python -B whole/fourteenth_tables.py --observations
python -B whole/fourteenth_retention.py
```
