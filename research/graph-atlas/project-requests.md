# How far can a request ID connect the logs?

The [frozen extractor](atlas/ApacheFields.pm) recognizes 1,132 log lines in the 180 tenth reports. [Within-report deduplication](results/tenth-observations.csv) leaves 1,082 lines. In 82 reports fewer than two survive. In 68 reports at least two lines have a parsed numeric date and time. No report has two with explicit UTC offsets. Use the same frozen inputs to isolate the effect of grouping. This experiment makes no claim about unparsed text, the running service or a missing log event.

The [new check](atlas/LogEvidence.pm) searches the entire retained line for UUIDs, ignores nil and all-ones sentinels, excludes lines with multiple different UUIDs and counts each distinct line once. For the UUID check only, parse English month names as well as numeric dates. The [older check](project-observations.md) looked for named correlation fields. A reused worker name alone never identifies a request.

| Reports | Any UUID | Same UUID on distinct lines | Repeated with dates | With two distinct offset-resolved instants |
|---|---:|---:|---:|---:|
| [Historical 341](results/project-opaque.csv) | 34 | 12 | 9 | 0 |
| Ninth primary 32 | 6 | 2 | 2 | 0 |
| Other ninth 183 | 29 | 11 | 11 | 0 |
| [Tenth 180](results/tenth-opaque.csv) | 39 | 16 | 15 | 0 |
| Tenth primary 41, included above | 10 | 4 | 4 | 0 |

## Checking the producer

All 16 tenth reports with repeats come from Falcon. The [source check](atlas/FalconContext.pm) reads the Git blobs at each pinned parent. It requires the Log4j layout containing the thread, nested diagnostic context, category and line number. It also checks for creation of a fresh UUID around the servlet dispatch and the corresponding cleanup.

* Twelve parents have [FalconAuditFilter](https://github.com/apache/falcon/blob/b6d2c134b979ce1bb130916992553a54c5e911ed/prism/src/main/java/org/apache/falcon/security/FalconAuditFilter.java#L58-L76). It renames the current thread, passes the ID to the response and restores the old name.
* Four use FalconAuthenticationFilter or BasicAuthFilter, which push the request ID after the user and HTTP operation into Log4j NDC and pop both entries after dispatch.

There are [18 repeated IDs across 67 lines](results/tenth-context.csv). All lines for 16 groups in 14 reports agree with the parent layout. In FALCON-1047 the UUID follows the operation, and in FALCON-1063 it precedes the user. Both parents expect it in the thread name. A different deployed build or logging configuration could explain the discrepancies. An exact parent match alone cannot identify the deployed build.

Among the compatible groups, 12 have at least two distinct category and line suffixes, and 11 span categories. Category names can be shared. The four primary reports with repeats are FALCON-1402, FALCON-1743, FALCON-577 and FALCON-616. Only the last two show multiple distinct suffixes. A shared request is useful evidence of co-occurrence. It does not show which field value was read, prove a write caused a failure or exclude an earlier request that populated a cache. Keep every method and preserve alternatives across request boundaries. No new ranking or hard pruning uses these IDs. No IDs, log text or user names are exported.

## Replay

From the atlas directory use the [cache layout](tenth-project.md#replay). Keep the original issue pages and pre-fix blobs available. Each report must pass its field digest and extracted line count. The check is offline and stops on a missing required blob.

```sh
prove atlas/log_evidence.t atlas/falcon_context.t
perl atlas/project_observations.pl "$W" 5 --opaque | cmp - results/project-opaque.csv
perl atlas/project_observations.pl --tenth "$W" 5 | cmp - results/tenth-observations.csv
perl atlas/project_observations.pl --tenth "$W" 5 --opaque | cmp - results/tenth-opaque.csv
perl atlas/project_observations.pl --tenth "$W" 5 --falcon | cmp - results/tenth-context.csv
GIT_NO_LAZY_FETCH=1 perl atlas/check_relocation.pl "$W" tenth | cmp - results/tenth-relocation.csv
```
