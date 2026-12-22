# Which distant edits does the report actually name?

[The 145 contact records](results/miss-contact.csv) combine verified issue fields, production patch digests and previously published target spans. This is a label audit. The original orders and metrics stay frozen. A matching name can be incidental. A missing name leaves other signals available.

| Historical group | Reports | File stem in log | File stem in frame | Method token in log | Any of these |
|---|---:|---:|---:|---:|---:|
| All difficult | 145 | 8 | 6 | 4 | 16 |
| Archive disjoint | 101 | 5 | 5 | 4 | 12 |
| Neither a receiver path nor an old Top-100 hit | 34 | 1 | 1 | 0 | 2 |

The frame test accepts Java coordinates and compares file stems case sensitively. The log test looks for a full identifier, including the dollar sign as part of a name. There are 1,001 accepted lines and 2,261 matching frame records across these reports. No matched file also has the direct method name or a line inside a direct span. Selection for difficult cases already excludes recognized edited frames. These numbers cannot characterize ordinary incidents.

Even a perfect lookup for every name match would add just five hits to the [distant order](distance-results.md) if it kept all existing successes. Its hypothetical result is 49/145. Extending the [stronger hindsight selection with free receiver paths](path-rescue.md) gives 95/145 against 116 required and 60/101 against 81 required on archive-disjoint projects. The only new reports beyond that selector are PIG-1591, QPID-8130 and SUREFIRE-1800. This limit assumes the other reports keep the same results. It does not bound new features or new orderings.

### Which families can benefit from name evidence?

The [historical families and orders](results/recurrent-paired.csv) use the original edit convention. The last column credits every report with a name contact as a success while preserving all distant hits. A matching file alone cannot justify that credit in production.

| Family | Reports | Registered hits | Distant hits | Name contact | Hypothetical union |
|---|---:|---:|---:|---:|---:|
| Conversion | 40 | 11 | 11 | 4 | 13 |
| Checks | 21 | 3 | 4 | 1 | 5 |
| State | 19 | 7 | 8 | 2 | 8 |
| Lifetime | 16 | 6 | 6 | 4 | 7 |
| Planning | 15 | 3 | 4 | 0 | 4 |
| Recovery | 11 | 5 | 7 | 3 | 8 |
| Concurrency | 10 | 3 | 3 | 1 | 3 |
| Uncertain | 7 | 0 | 0 | 0 | 0 |
| Dispatch | 5 | 1 | 1 | 1 | 1 |
| Nonmethod | 1 | 0 | 0 | 0 | 0 |

For conversion and checks together the hypothetical union reaches only 18 of 61 reports. Planning has no name contacts. For those cases the next experiment tests whether data activity in the same file can help locate a method outside the call path.

### Label quality

Of 650 historical labels, 647 own at least one changed old line or insertion gap among the target spans. BROOKLYN-313, PIG-1591 and WHIRR-363 each have one enclosing-only label. Of the direct owners, 611 touch existing lines. In nine reports the only method contacts are insertions. New declarations, configuration, integration tests under legacy path rules, formatting and fixes that only improve diagnostics all complicate causal attribution. One missing pair of pre- and post-fix integration-test blobs in the local PHOENIX-1005 mirror was recovered using the exact Git object IDs from both trees. The check fails if a required patch is missing.

## Source checks for all 34 misses

Each row identifies a changed behavior or a limitation of the label. The last column proposes a small distinguishing observation to collect during a controlled replay. We have no incident trace for these observations. The [case ledger](results/path-rescue-cases.csv) retains ranks, graph reach and retrieval status. References to old and new trees are in the corresponding intake pairs files.

| Issue | What the edit changes | What would distinguish executions |
|---|---|---|
| DRILL-1948 | Repeats an external read into a local view | [Requested bytes, read count, cursor and consumer range](page-contract.md) |
| DRILL-2758 | Moves parent and input cleanup later | Resource identity and order of final uses and releases |
| DRILL-6746 | Handles interruption and releases batches in cleanup | Poll outcome, interruption and release for each batch |
| DRILL-6764 | Projects right fields relative to the left width and the extra column | Input width and generated indices |
| FALCON-1969 | Extends response decoding beyond a bad-request branch | Status, entity type and fallback read count |
| FALCON-577 | Changes which time supplies a day offset | Dataset context, effective time and resulting day |
| FREEMARKER-42 | Dispatches between sequence and collection access | Runtime interfaces and selected access operation |
| HAMA-950 | Gates setup on the first iteration and adds output | Setup count by vertex and iteration, with other changes isolated |
| IVY-257 | Adds download diagnostics and renames a parameter | Check for any change to the requested resource or destination |
| JDO-246 | Changes query tests and expected results | Confirm test-only scope before interpreting a hit |
| JSPWIKI-932 | Iterates over a copy of the collection | Collection identity and changes during iteration |
| JUDDI-985 | Moves class registration into a list and changes configuration | Set of mapped classes and provider versions |
| MRELEASE-232 | Checks for absent POMs at creation and deletion of backup files | Presence at both call boundaries |
| NUTCH-2386 | Escapes two additional path characters | [Character before normalization and URI acceptance](project-actions.md) |
| ODE-894 | Persists a new message explicitly | Entity identity and persistence state before the next lookup |
| PDFBOX-2214 | Requires a graphics stack depth above one before restoration | Stack depth before and after the operation |
| PIG-1591 | Propagates an error inside a nested iterator | The caught exception and whether hasNext returns normally |
| PIG-1731 | Removes the plan comparison from equality | Object pair recurrence and comparison result |
| PIG-1917 | Handles quoted properties and token boundaries | Token lengths and quote boundaries on both sides |
| PIG-5383 | Converts to bytes before constructing a writable | Runtime type and conversion result |
| PLC4X-163 | Reverses a size comparison and handles primitive arrays | Bits requested, bytes remaining and array component type |
| QPID-3498 | Moves receiver initiation and checks sender liveness | Start and first-send order with thread liveness |
| QPID-5205 | Looks up the configured object for an alternate exchange | Identity of the model object and resource |
| QPID-6066 | Adds a compatibility setting to the queue-depth guard | Property value, binding outcome and request issued |
| QPID-6968 | Restores position via the wrapper | Wrapper mark and delegate position after reset |
| QPID-7196 | Moves logging setup into earlier static initialization | First property assignment and first read across classes |
| QPID-8106 | Changes the destination lookup during alternate binding | Lifecycle state at lookup and returned object |
| QPID-8130 | Replaces a narrowing time subtraction in a callback | [Both comparison signs near the integer boundary](eleventh-review.md) |
| SCB-2857 | Retains gauges and unregisters them at destruction | Registry membership for the same endpoint after teardown |
| SUREFIRE-1614 | Moves reporter ownership to the outer invocation | Capture start, discovery, failure and close order |
| SUREFIRE-2063 | Collapses whitespace in arguments | Token boundaries before and after interpolation |
| SYNAPSE-131 | Changes debug output and a trace message | Compare message semantics with tracing enabled and disabled |
| USERGRID-1056 | Transfers version filtering into aggregation | Candidate versions and accepted rows across scroll pages |
| USERGRID-647 | Removes a typed branch in a reverse traversal | Requested direction, filter choice and returned edge direction |

## Verify

Use the atlas directory and the original intake mirrors W including all modified production blobs. The [reader](atlas/miss_contact.pl) needs Perl, jq, ripgrep and Git. It disables lazy fetching, checks the issue field digest and the number of production files, then intersects every old line or insertion gap with the historical spans. The [tests](atlas/miss_contact.t) cross-check the earlier independent patch receipts where available.

```sh
perl atlas/miss_contact.pl "$W" | cmp - results/miss-contact.csv
prove atlas/miss_contact.t
```
