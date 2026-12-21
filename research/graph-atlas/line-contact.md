# Where a trace lands inside the edited method

**One of 24 edits has a saved exact-line trace through a modified old line.** The trace ending at the constructor in EAGLE-491 is the only one. Two more end next to a pure insertion. The location check follows one stored path per reachable method. A different path in the same graph may lead closer to a change.

[Per-method ledger](results/line-contact.csv) · [Graph nodes and edges](whole/results/line-transfer/hops.csv) · [Full transfer comparison](whole/LINE-TRANSFER.md) · [Signal quality](whole/LINE-QUALITY.md) · [Source review](seventeenth-review.md)

## Local variables can connect methods without shared state

The exact-line search starts from matched log calls and expressions on observed frame lines. Among 24 edits in ten previously studied reports, it reaches 13, including seven of the twelve behavior edits. Seven of the 13 saved traces start at a log. The other six start at an observed line. Ten contain an instance field, nine a parameter, four a local declaration and zero a static field. These sets overlap. Three paths have no field at all. CARBONDATA-94 reaches the validation result via a conditional and two returns. The boolean at line 311 is 19 lines from the nearest insertion boundary in the method. The method result node is on the declaration at 286 and gives a misleadingly close gap of five lines.

[SLIDER-905](https://issues.apache.org/jira/browse/SLIDER-905) shows how a request outlives a stack frame. Reading the graph backwards from the failure line gives this chain.

| Source in the parent revision | Evidence |
|---|---|
| [ContainerRequestOperation, lines 26–38](https://github.com/apache/incubator-retired-slider/blob/9104caad859981d070973ca22c62498362a640f1/slider-core/src/main/java/org/apache/slider/server/appmaster/operations/ContainerRequestOperation.java#L26-L38) | execute reads request at 38. Field 77831 at 26 connects this read to the constructor write at 29. The assignment reads parameter 77833 at 28. |
| [OutstandingRequestTracker, lines 343–345](https://github.com/apache/incubator-retired-slider/blob/9104caad859981d070973ca22c62498362a640f1/slider-core/src/main/java/org/apache/slider/server/appmaster/state/OutstandingRequestTracker.java#L343-L345) | Argument 83525 reads local 83519, initialized by call 83521 to escalate. |
| [OutstandingRequest, lines 230–253](https://github.com/apache/incubator-retired-slider/blob/9104caad859981d070973ca22c62498362a640f1/slider-core/src/main/java/org/apache/slider/server/appmaster/state/OutstandingRequest.java#L230-L253) | Result 82998 connects the call to the returned field at 252. The [fix](https://github.com/apache/incubator-retired-slider/commit/7a8f39f46a140f560efb5ced8cf344f7b6b87327) changes line 250 and adds a check immediately before the return. The old score ranks this method 12th. |

One other trace continues through issuedRequest to a write in buildContainerRequest. The same object field is overwritten on line 251 of escalate. A may-flow edge through field identity does not tell us which write supplied a particular invocation. The graph also cannot recover the request's actual node labels.

For EAGLE-491, the read at 114, field at 36 and write at 60 are enough to identify the constructor in this snapshot. [Removing one position at a time](whole/results/line-transfer/positions.csv) shows that removing line 114 alone changes its isolated rank from 1 to 16. Keeping just that position among the six frames restores rank 1 with the same log roots.

## What changes in Top 10

[Independent reaggregation](results/line-replay.csv) checks the two sets of edit ranks against the original 24 labels, roles and previous predictions. All ten reports stay in the denominator, including those with no surviving label. The base here is the intake 16 model. On intake 17 the union of compiler rules gave the same ranks for the edits.

| Labels accepted in development | Reports with a label | Base | Distance two | Isolated | [Shared numeric branch](whole/SHARED-NUMERIC.md) plus overwrite |
|---|---:|---:|---:|---:|---:|
| Any edit | 10 | 4 | 4 | 4 | 5 |
| Exclude formatting and unrelated changes | 9 | 3 | 4 | 4 | 5 |
| Change to the failing behavior | 8 | 1 | 2 | 2 | 3 |

The last comparison was developed on the same reports. CARBONDATA-2016 motivates the numeric rule. EAGLE-491 motivates the overwrite and isolated rules. The isolated rule has no trigger on 228 earlier cases. These gains cannot be counted as independent successes.

## Limits with the stronger base

For an optimistic bound, allow perfect selection of an edited method anywhere on a given route, while retaining every base hit. The [earlier calculation](line-ceiling.md) used initialization. This one repeats it with the stronger archived model. The same 228 historical cases include development and training data. The 157 without archive overlap have also been studied.

| Route set or score | Historical | Without archive overlap |
|---|---:|---:|
| Base | 75 | 53 |
| Promote all production methods at distance two | 65 | 48 |
| Abstain if that tier contains at least ten methods | 75 | 52 |
| Perfect choice in the tier plus all base hits | 76 | 53 |
| Ten data views plus base, optimistic | 163 | 105 |
| Add directed calls, optimistic | 166 | 107 |
| Add unrestricted mixed call traversal, optimistic | 215 | 145 |
| Required for four fifths | 183 | 126 |

Abstaining on [large tiers](whole/LINE-PLACEBO.md) merely recovers the historical total. The only rescued miss is on a project already present in the archives. For the disjoint projects, an estimated 21 additional reports would still need evidence beyond those ten data views, even granting perfect selection and retaining all base hits. The mixed-call search has enough coverage in principle. A path through a common caller is weak evidence of a shared incident.

## Reproduction

[The location check](atlas/line_contact.pl) compares the graph identities, node continuity, declaration IDs on reads and writes, target ownership and path lengths to saved tables. It compares all nodes owned by the edited method against a zero-context Git diff. Count old lines removed or replaced separately from pure insertions inside the span. For an insertion between lines x and x+1 both lines have zero boundary distance. The end columns use only the last node. A missing distance means the path or the relevant hunk type is absent. Other methods in the ledger are the distance-two controls including two non-production declarations.

[The score check](atlas/line_replay.pl) reconstructs the totals from the per-edit worst ranks and checks the reports, pools, overlap, control values and unchanged prediction hashes when a tier is empty. Do not silently substitute reruns for the three failed initial compiler invocations. The two line rules have complete receipts. The shared numeric comparisons are shown only for development. Use the complete intake 17 mirrors with the changed pre- and post-fix blobs available locally.

```sh
perl atlas/line_contact.pl "$W/seventeenth" > "$W/contact.csv"
cmp "$W/contact.csv" results/line-contact.csv
perl atlas/line_replay.pl > "$W/replay.csv"
cmp "$W/replay.csv" results/line-replay.csv
SEVENTEENTH_INPUTS="$W/seventeenth" prove atlas/line_contact.t
```
