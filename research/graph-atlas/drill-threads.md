# Separating queries from fragment executions in Drill logs

We found 312 distinct recognized log events with a source-backed thread label in 89 of the 130 Drill reports in [intake fourteen](fourteenth-inputs.md). Of these reports, 44 repeat a query ID. Only 40 repeat the full coordinator or fragment label. The distinction matters when reconstructing execution from a pasted log.

## Link the name to its producer

We inspected the same three files at each bug's parent commit, checking 390 file occurrences across 100 distinct blobs. [The version ledger](results/drill-threads.csv) pins each blob. Both name templates matched in 127 parents. The three unmatched versions belong to DRILL-405, DRILL-406 and DRILL-431. None had a matching printed label. A template only establishes what this source *can* emit.

For example, at the parent of DRILL-8442, [QueryIdHelper](https://github.com/apache/drill/blob/8fcf0ebff6b96be9b58800003f7a738cf8873afb/exec/java-exec/src/main/java/org/apache/drill/exec/proto/helper/QueryIdHelper.java#L30-L47) constructs a UUID from both halves of a query ID. [Foreman](https://github.com/apache/drill/blob/8fcf0ebff6b96be9b58800003f7a738cf8873afb/exec/java-exec/src/main/java/org/apache/drill/exec/work/foreman/Foreman.java#L242) adds the foreman suffix. [FragmentExecutor](https://github.com/apache/drill/blob/8fcf0ebff6b96be9b58800003f7a738cf8873afb/exec/java-exec/src/main/java/org/apache/drill/exec/work/fragment/FragmentExecutor.java#L281-L284) uses the same query ID with the major and minor fragment numbers. Both workers restore their thread names. The string identifies a role during work and cannot identify the physical thread for its lifetime.

## How many joins are questionable?

Deduplicate recognized lines within each report. Accept one well-formed label in brackets before the severity, within the first 180 characters. Ignore UUIDs in message text. DRILL-802 contributes the extra repeating group beyond the [43 found by the generic UUID rule](mechanism-scores.md). Its two lines agree on the fragment and one line also contains another UUID.

| Relationship of two tagged events in one report | Reports | Unordered pairs |
| --- | ---: | ---: |
| Same query and foreman | 20 | 253 |
| Same query, major and minor fragment | 27 | 356 |
| Foreman to fragment within a query | 10 | 173 |
| Different fragments within a query | 5 | 42 |
| Different queries | 10 | 355 |

The pair classes are disjoint. A report can contribute to several classes. Treat cross-fragment and cross-role pairs as possible handoffs. A single stack cannot be inferred from query identity. Even an identical fragment label cannot exclude retries. Twenty reports contain at least one pair crossing a query, role or fragment boundary. We therefore retain the full candidate set. This audit leaves the primary ranking unchanged.

For runtime validation, record the attempt and message IDs on both ends of a handoff, the fragment identity and the local event counter. To test a single-execution explanation, require matching attempts and a consistent dependency order. A common query alone fails this test. No raw UUIDs, messages or timestamps are in the table.

## Replay

Use a Drill mirror with the three source blobs available at every pinned parent and the matching Jira pages under the fourteenth cache. The reader disables lazy fetch, checks field digests and line counts and accounts for every possible pair.

```sh
prove atlas/drill_threads.t
perl atlas/drill_threads.pl "$CACHE/fourteenth" | cmp - results/drill-threads.csv
```
