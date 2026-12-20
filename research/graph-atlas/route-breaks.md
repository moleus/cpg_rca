# Which off-stack reports require new evidence?

[144 report rows](results/route-breaks.csv) · [Classification](atlas/route_breaks.pl) · [Paired inputs](results/state-contrasts.csv) · [Prompt counts](results/prompt-audit.csv)

Each report enters the first applicable row. Start with the same initialized Top 10. Then allow an oracle to pick any of three evidence lists (plain, residual, joint) if the list alone has a Top-10 edit. Next allow it to find **any** edited method reached by the existing expression paths, regardless of competing methods. These permissions intentionally overstate the opportunities for [the tested promotion rules](evidence-budget.md). None is a deployable selector.

| First applicable observation | Ninth to eleventh | Twelfth |
|---|---:|---:|
| Initialized hit | 34 | 8 |
| Additional text opportunity | 7 | 2 |
| Value path within 24 edges | 23 | 3 |
| Receiver path within 24 edges | 3 | 2 |
| Receiver path only with unlimited depth | 13 | 1 |
| No log or frame expression root | 1 | 3 |
| Only a bidirectional method route among these checks | 26 | 6 |
| Neither route from these roots | 11 | 1 |
| Total | 118 | 26 |

Even perfect selection in the first five rows reaches only 80/118 and 16/26. The respective thresholds are 95 and 21. Methods with matched templates can have zero recognized call sites. Method routes start from matched methods and can therefore exist without expression roots. This bound applies to the specified evidence, roots and historical labels. For instance, adding raw frame locations reaches an edit for ZEPPELIN-3818, which has seven edited methods in the bidirectional call graph and none in the unlimited receiver search. The raw-method variant reaches two. Neither observation establishes the executed path.

## When a proposed value exposes the wrong input

In [MRELEASE-697](https://issues.apache.org/jira/browse/MRELEASE-697) the terminal proposes version 1 and a tag ending in 1-SNAPSHOT. The accepted version and effective tag format remain unobserved. The [parent](https://github.com/apache/maven-release/blob/8781b148a0693e2f9b5d6cf15a46936f1c322dd5/maven-release-manager/src/main/java/org/apache/maven/shared/release/phase/InputVariablesPhase.java#L109-L142) checks a mapped releaseVersion. The custom formatting branch reads project.getVersion() into the interpolation map. The fallback directly uses releaseVersion. The [change](https://github.com/apache/maven-release/commit/c970a00dc831048ab02dcbcb07e43af886a5b4af) uses the mapped local in both branches. The graph maps the single label at rank 55. Both matched methods lack recognized log calls in the frozen run. There is no stack match.

A [separate audit](atlas/prompt_audit.pl) verifies Jira field digests and recognized line counts. It screens question lines ending with a proposed value followed by two colon delimiters. It pairs an earlier version prompt with a tag prompt for the same coordinates. Two of 178 reports have such pairs. All four lines fall outside the log recognizer. The second report, MRELEASE-364, has matching versions. The pattern was developed after inspecting the incident. It is too rare to explain general performance and contributes no ranking credit.

The [small model](atlas/state_contrasts.pl) crosses a matching or snapshot project version, a present or missing mapping and three tag formats. A missing mapping rejects the request. Only the version-consuming format with a valid mapping and a divergent project value yields the unexpected suffix, once in 12 parent cases and zero in 12 fixed cases. In the CSV the first three inputs are project version, mapped version and format. The observation records the modeled tag or rejection.

## When a local copy preserves an obsolete reference

In [PHOENIX-1005](https://issues.apache.org/jira/browse/PHOENIX-1005) a write after dropping an index attempts to update that index. The [parent](https://github.com/apache/phoenix/blob/074e5fba6027a694b03ada626bd8bad371a6ce1a/phoenix-core/src/main/java/org/apache/phoenix/schema/PMetaDataImpl.java#L226-L282) copies the metadata cache into a local variable. Adding an index updates its own key and its parent's list. Removing it deletes the key while retaining the list entry. Returning the copy lets a subsequent caller observe inconsistent state. The [change](https://github.com/apache/phoenix/commit/6fdd2dbc323af377236d27c68d8ac2c71d56bf3a) replaces the cached parent after removing the reference from a fresh list. This needs neither a static variable nor a shared call stack. Even with 34 frame call roots and one log root, no edit is reached via unlimited receiver traversal. All three labels are reachable via method traversal. Two are integration tests. Only removeTable is production code.

The model crosses parent presence, a sibling index and four operations. It checks the number of references to I against presence of its key when the parent is cached. A drop leaves a stale entry and a drop followed by re-addition duplicates it in this model. Ordinary replacement and read controls pass. There are four violations among 16 parent scenarios and zero among 16 fixed scenarios. The sibling count remains unchanged. The CSV records parent presence, sibling presence, operation and reference count. The model assumes a single tenant and matching index identities. It cannot establish the client's cache contents or server failure sequence.

Both models check the pinned first parents and complete source differences after whitespace and line-comment removal. They exercise selected semantics without running Apache code. The discriminating observations would be the origin of the interpolation value, and cache key membership together with the parent list before and after the operation. Collecting just more call sites does not supply these values.

## Reproduction

From graph-atlas, with the [twelfth cache](twelfth-inputs.md) including the two pairs of source blobs, run

```sh
perl atlas/route_breaks.pl | cmp - results/route-breaks.csv
perl atlas/prompt_audit.pl "$W/twelfth" | cmp - results/prompt-audit.csv
perl atlas/state_contrasts.pl "$W/twelfth" | cmp - results/state-contrasts.csv
```
