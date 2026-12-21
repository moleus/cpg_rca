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

The limited graph input takes six logger methods and ten stack methods after matching. That removes 38 logger matches in seven reports and 1,306 stack matches in 127. Cutting raw frames before matching is a different intervention. The all-roots view also supplies raw positions for separate diagnostics. The two primary witness searches use the logger and stack method roots. Both method limits change together, so the score difference does not isolate either one.

From the graph-atlas directory after preparing the pre-fix source index and roots, reproduce this audit with the same environment as [the main run](FOURTEENTH.md).

```sh
python -Bm atlas.fourteenth_observations "$W"
python -B whole/fourteenth_tables.py --observations
python -B whole/fourteenth_retention.py
```

## What was measured in the original 30 runs?

The [original table](https://github.com/moleus/cpg_rca/blob/61aee5224dc357846c9017a79742b81e2ff782aa/research/rca-evidence/ob/results.csv) ranks the injected **service**. Each run has ten observed container names, nine application services and Redis. There are ten distinct service and fault combinations, each injected three times. The label is emailservice in 15 runs, adservice in nine, cartservice in three and currencyservice in three. A uniformly random ordering of ten candidates gives expected Top 1 of 10% and expected MRR 0.293. An always-emailservice rule chosen after observing this label imbalance gets 15/30. This is a retrospective reference, not a held-out prior. The new evaluation ranks individual edited methods across project trees.

The [service scorer](https://github.com/moleus/cpg_rca/blob/61aee5224dc357846c9017a79742b81e2ff782aa/research/rca-evidence/ob/eval/rca_rank.py) tests whether the body contains an indented Java or Python frame pattern. Such a record contributes to both the error and stack counters of the emitting container. Frame text is not resolved against the source tree by that scorer. The [case ledger](https://github.com/moleus/cpg_rca/blob/61aee5224dc357846c9017a79742b81e2ff782aa/research/rca-evidence/deep/rpc/all_cases.csv) shows 11 flagged records in 439,914 before injection across 11 runs and 2,695 in 434,714 afterwards across 20 runs. These are counts of matching records. Neither complete exception counts nor unique stack traces can be inferred from them.

| Original service ranking | Top 1 out of 30 | MRR |
|---|---:|---:|
| Count errors after injection | 3 | 0.400 |
| Change in errors | 6 | 0.450 |
| Change in message volume | 20 | 0.771 |
| Log rank fusion | 18 | 0.756 |
| Log rank fusion after removing stack-bearing records | 5 | 0.498 |
| Logs plus all RPCs | 24 | 0.882 |
| Logs plus scoped RPCs | 25 | 0.900 |
| Logs plus two manually selected phrases | 25 | 0.900 |

The two phrases were selected during exploration. They are a weak control for transfer to another deployment. The [RPC name comparison and repeat-aware tests](https://github.com/moleus/cpg_rca/blob/61aee5224dc357846c9017a79742b81e2ff782aa/research/rca-evidence/deep/rpc/README.md) found seven scope gains over logs concentrated in three scenario groups, with two-sided p = 0.25. For the [5,165-report Apache catalogue](https://github.com/moleus/cpg_rca/blob/61aee5224dc357846c9017a79742b81e2ff782aa/research/rca-evidence/quality/catalog.csv), the unit is an issue with log evidence and a linked commit. Of those rows, 4,185 carry the detailed audit flag. The 25 repositories include 408 Hive reports. Treat the catalogue as a report and revision index, without assuming complete runtime capture.

## Reconciling the original archive

The [replay](fourteenth_archive.py) reads the [Git snapshot](../rca-1482-lab.zip) as data. It verifies the ZIP digest, CRCs and internal checksums, reconstructs all 90 service ranks from saved votes and re-aggregates frozen method ranks. Extraction of raw logs and fitting the archived method rankers are outside this replay.

```sh
python -B whole/fourteenth_archive.py rca-1482-lab.zip
```

**How many competitors?** A positive vote in at least one channel is required. The [candidate names by run](results/fourteenth/archive-services.csv) give identical pools for logs and scoped RPCs. In 29 runs there are nine candidates. In re3ob_emailservice_f4_3 there are eight because adservice also receives no vote. Redis never has a positive vote. The unrestricted RPC channel adds productcatalogservice in every run. The injected service always makes the pool. Shuffling within the observed pools gives expected Top 1 of 11.16% and MRR 0.3152 for logs or scope, and 10.04% and 0.2936 for unrestricted RPCs. This conditions on the information used to form each pool.

**How can the direct group improve while the total barely changes?** The [method table](results/fourteenth/archive-methods.csv) follows the archived study/verify.py. Of 1,482 distinct fixes, it uses the 1,340 outside the replication stage for the distance analysis. The near group is defined by a direct call in either direction between a logging method and a known edited method. It requires the answer. The method count has a median of 27,949 across all reports. The text and name comparator is orig_simple and the richer model is orig_full. Both use a retrieval pipeline with graph information, so this is an incremental comparison. Pure BM25 got 224 hits.

| Cases | N | Simple Top 10 | Full Top 10 | Gains / losses | Project sign-flip p |
|---|---:|---:|---:|---:|---:|
| Direct, excluding replication | 172 | 105 | 126 | 26 / 5 | 0.00684 |
| All others, including replication | 1,310 | 238 | 220 | 18 / 36 | 0.0603 |
| Total | 1,482 | 343 | 346 | 44 / 41 | 0.824 |

The original paired exact test treats the 31 discordant direct cases as independent and gives p = 0.000192. Here we exactly flip each project's net hit difference as a block. Neither test adjusts for exploratory subgroup selection. Including the four direct replication cases gives 109 to 129 hits in 176. The archive marks a reported stack in 978 issues, but the Java method ranker did not ingest that stack. Their counts go from 209 to 205, against 134 to 141 for the 504 without one. These groups differ in other ways. The contrast cannot estimate the effect of deleting stacks.

**What did message order add?** The [sequence table](results/fourteenth/archive-order.csv) distinguishes 359 pairs from the nested 177 longer sequences. A forward route exists for 148 pairs. Of these, 68 also admit the reverse order. In 36 the forward constraint shrinks the neighborhood. Summed neighborhood sizes on the 148 go from 3,575 to 3,179. The neighborhood contains an edit in 21 cases either way. The matched ranking stays at 82/359 with zero changes in hit status. The graph-based ranking similarly stays at 79/359. Even among 140 pairs selected by a shared thread, the matched result is 39 both ways. Among 32 pairs with a repeated UUID, 12 admit a forward route and zero contain an edit in its neighborhood. The UUID cut overlaps other groups. Neither a thread nor a UUID establishes request identity. No selected pair had the explicit request-like ID category defined in study/pairs.py.

For the 177 sequences of three to five messages, there are 34 forward routes and **four** ordered neighborhoods containing an edit. Under free permutation the latter count is five. The matched ranking goes from 40 to 39 hits and the graph ranking stays at 39. The denominators cannot be pooled. Direction is informative for pruning in these examples, with no additional Top 10 successes.
