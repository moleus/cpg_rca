# Can we rule out a path by ordering the reported events?

The [older request audit](project-requests.md) found that a request could visit a conditional more than once. We repeated the checks on [626 snapshots](results/event-clock47.csv), including the newly scored reports. The analysis uses the retained log lines in their existing order, with the original 180-character recognition prefix and 2,000-character line limit. Each input must reproduce the published field hash, count, repository and parent.

| Panel | Reports | Records | Distinct within report | At least two distinct | At least two dated | At least two dated with offsets | Repeated UUID |
|---|---:|---:|---:|---:|---:|---:|---:|
| All snapshots | 626 | 5,464 | 4,433 | 380 | 162 | 2 | 29 |
| Historical difficult | 145 | 1,001 | 878 | 95 | 58 | 0 | 18 |
| Latest intake | 178 | 2,498 | 1,794 | 112 | 30 | 1 | 2 |

The four right columns count reports. Distinctness compares exact retained text. The timestamp count requires one recognized numeric date with a time in the prefix. A date without a usable offset can still support a relative comparison given a common clock. We do not have that guarantee here. We checked both reports with two or more offset-resolved records directly. In MRELEASE-1022 both times follow Maven's `Finished at` marker. In MBUILDCACHE-80 all three do. Neither sequence identifies successive branches inside one method.

No report repeats an accepted named invocation, request, correlation or trace ID across distinct lines. The [extra check](atlas/event_clock47.pl) permits a space in those labels, unifies version-zero traceparent headers with trace IDs and requires both trace and local span for a shared span. It ignores ambiguous lines. The parent span in an incoming header can differ from the local span. The UUID check recognizes additional dates with English month names. No repeated UUID has two distinct resolved instants. These are parser observations on supplied fragments. They cannot rule out correlations in richer traces.

## Pruning decision

Keep the existing static exclusion of opposite arms in **one evaluation**. For example, two executions of the same conditional in a loop can take opposite arms inside a single invocation. Thread, request, span and wall-clock order do not rule this out. These records justify no additional hard exclusion based on identity and time. No methods are removed. A failed parse remains unknown.

A useful runtime check would record a stable build and site, an invocation identifier, an evaluation counter inside that invocation and the selected arm. Link a producer's write and consumer's read using an object or message identity and a version. This distinguishes repeated evaluations and overwritten values. Such evidence is unavailable in this measurement.

Run `ARCHIVE_INPUTS="$W" prove atlas/log_evidence.t atlas/event_clock47.t` from the atlas directory. Without the private input cache the tests cover the published table and positive and negative parser controls. No IDs, log text or individual times are published by the scan.
