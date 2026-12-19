# Promoting up to three candidates

[Protocol](../project-slots.md) · [Development cases](results/slots-development.csv) · [Eleventh cases](results/slots-eleventh.csv)

All 118 initialized ranks, pool sizes and mapped label counts match the frozen prior audits. The three complete projections contain 1,484,816 candidate occurrences and 627 mapped edits across these reports. All 25 channel and selection tests passed. Each entry below gives Top-10 hits and paired gains/losses against initialized. Outside excludes edits in the broader frame files. The views overlap.

| Cases | n | Initialized | Names | Path | Joint | Nearest | Names + nearest |
|---|---:|---:|---:|---:|---:|---:|---:|
| Ninth | 32 | 11 | 11 (+0/−0) | 11 (+0/−0) | 11 (+0/−0) | 11 (+0/−0) | 10 (+0/−1) |
| Ninth outside | 26 | 9 | 9 (+0/−0) | 9 (+0/−0) | 9 (+0/−0) | 9 (+0/−0) | 8 (+0/−1) |
| Tenth | 41 | 12 | 11 (+0/−1) | 12 (+0/−0) | 11 (+0/−1) | 11 (+0/−1) | 11 (+0/−1) |
| Tenth outside | 37 | 11 | 10 (+0/−1) | 11 (+0/−0) | 10 (+0/−1) | 10 (+0/−1) | 10 (+0/−1) |
| Eleventh | 45 | 11 | 12 (+1/−0) | 11 (+0/−0) | 12 (+1/−0) | 11 (+0/−0) | 12 (+1/−0) |
| Eleventh outside | 37 | 8 | 9 (+1/−0) | 8 (+0/−0) | 9 (+1/−0) | 8 (+0/−0) | 9 (+1/−0) |
| Eleventh except Qpid | 22 | 3 | 4 (+1/−0) | 3 (+0/−0) | 4 (+1/−0) | 3 (+0/−0) | 4 (+1/−0) |

The joint selection loses FALCON-829 (10 to 11) during development. In the eleventh group it gains SUREFIRE-1800 (23 to 2). The names list alone puts that edit first. The route proposal alone leaves it at 23. Neither crossing needs the third list. Names also consult path indicators to break priority among eligible methods. This comparison cannot isolate a purely lexical model. No other joint gain or loss appears. The sole gain survives the unique and outside checks.

## Independent synthetic resource control

[Probe](../runtime/PoolLifecycleProbe.java) · [Fourteen rows](results/ninth/pool-lifecycle.csv)

Three JDK 21 runs of `java -XX:ActiveProcessorCount=1 runtime/PoolLifecycleProbe.java` were byte-identical (SHA-256 `c81c1d256ba054448e75362e465ce00c9c2e8782172e79d5cc828f7afdc39372`). Seven scenarios compare wrapper and underlying client keys. Unwrapping releases the resource for the same client and owner. Only at capacity one does the next outcome change from FULL to OK. Spare capacity masks retention. Cold start, connection refusal, another owner, another client and skipped release are unchanged. This synthetic control cannot identify which sequence occurred in a real incident.
