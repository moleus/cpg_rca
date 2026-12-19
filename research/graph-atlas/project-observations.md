# Which log events can support pruning?

The [unnamed UUID check](project-requests.md) adds all 180 tenth reports and checks actual Falcon servlet filters and logging layouts.

[Per-report measurements](results/project-observations.csv) · [Extraction](atlas/project_observations.pl) · [Parser](atlas/LogEvidence.pm) · [Counterexamples](atlas/log_evidence.t)

The report is a container for observations. One report can interleave requests or show examples from several runs. Even a single request can execute a conditional repeatedly.

| Group | Reports | Recognized lines | Distinct within report | Fewer than two distinct lines | Two full dates with times | Two with explicit offsets | Same bracketed thread pattern | Shared explicit ID |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Historical strict |341|2243|2075|163|81|1|19|0|
| Ninth strict |32|176|176|15|7|0|2|0|
| Other ninth inputs |183|2475|2022|88|58|0|6|0|

The last five columns count reports. Dates count parseable records and can tie. The two primary reports with a repeated thread-like marker are NUTCH-3174 and OWB-1220. Worker reuse and repeated invocations remain possible in each. No recognized line in these cohorts even contains one of the tested ID names in the wider case-insensitive spelling check. An opaque identifier in an unlabeled position, a nonstandard field, a token outside the first 2,000 characters, a missing line or the original production trace could change that result.

## Rule and limitations

Require the pinned Jira field digest and the original log count for each of the 556 reports. Deduplicate identical recognized lines within each report before matching repeated keys. The stricter matcher accepts named trace, span, request, correlation or invocation IDs and the trace portion of a traceparent field. It compares values within a key namespace, rejects ambiguous values of the same key on a line and uses a minimum of five characters. Count named threads separately. The bracket heuristic recognizes common Java worker names and main within the first 180 characters. It cannot certify thread identity. No underlying identifier or log content is released.

The date diagnostic recognizes a single numeric calendar date and time with seconds in the prefix, optionally with fractions. Only explicit UTC or a valid numeric offset can contribute a comparable instant. Reject invalid calendar dates, treat negative zero offset as unknown, normalize valid offsets and preserve up to nine fractional digits. No ordering is assigned on parse failure or from the position in pasted text. Even distinct times sharing an ID do not prove a single invocation or establish clock synchronization.

In the [earlier conditional audit](RESULTS.md), 1,918 of 22,363 site pairs occupy opposing branches. Both sites cannot execute in a single evaluation of that conditional. Keep this exclusion scoped to that evaluation. These observations cannot justify removing an entire method or eliminating a producer outside the visible stack. Keep the candidate union unchanged. A useful next runtime check records the evaluation or iteration ID, a propagated request ID, a monotonic event counter and the identity of the receiver or storage key at each write and read.

## Replay

From the atlas directory use the pinned Jira cache for all eight input batches. The final parameter is an optional pause in milliseconds between input pages.

```sh
prove atlas/log_evidence.t &&
perl atlas/project_observations.pl "$W" 90 > "$W"/project-observations.csv &&
diff -u results/project-observations.csv "$W"/project-observations.csv
```
