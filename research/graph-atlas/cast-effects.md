# When an edited method is insufficient to explain a cast failure

**DRILL-3554 needs a change outside the recorded method to choose the expected type in the two-input resolver. DRILL-2590 leaves the resolver's result for the reported types unchanged.** These are two historical examples from one repository. No ranking changes or new hits are credited.

[All four combinations, both input orders](results/cast-effects.csv) · [Reader](atlas/cast_effects.pl) · [Checks](atlas/cast_effects.t) · [Variable paths and diagnostic parsing](variable-witnesses.md#two-static-field-paths-in-drill) · [Return checks](variable-returns.md)

## From a local set to a failing cast

For each problem, four structured continuations after an error describe the same missing conversion. The reader validates the original issue field hash and checks the frame line against the pinned source. Reconstruct the local set `rule` at each allocation, collect its members, and associate them with the target key at the subsequent insertion into static `rules`. Lookup uses the **target** as key and tests membership of the **source**. A second static map supplies type precedence. Its initialization is outside the named methods. The resolver combines the predicates and the caller uses its result to set the output type.

Both [graph witnesses](results/variable-returns.csv) have 24 steps and include the static field. In both, the first witness has a return mismatch and a consistent alternative takes 26 steps. The saved field link starts at allocation and omits the membership edit. Both methods have a data path, zero quantized credit and no mixed call path from the registered roots. A method-only call traversal misses a write during class initialization. For these examples, reason about the key, the member, the priority and the consumer separately.

| Pair and output | Both old | Changed membership alone | Changed precedence alone | Both patched |
|---|---|---|---|---|
| TIME and TIMESTAMP | TIMESTAMP | no common type | TIME | TIME |
| BIT and BIGINT | BIGINT | BIGINT | BIGINT | BIGINT |

### DRILL-3554

The [reader of the two inputs](https://github.com/apache/drill/blob/6d5d7cc27140963291e76eac72218b862aa6af45/exec/java-exec/src/main/java/org/apache/drill/exec/physical/impl/union/UnionAllRecordBatch.java#L445-L468) requests an output type. At [the observed error](https://github.com/apache/drill/blob/6d5d7cc27140963291e76eac72218b862aa6af45/exec/java-exec/src/main/java/org/apache/drill/exec/physical/impl/union/UnionAllRecordBatch.java#L225-L229) a cast expression has produced a diagnostic. In the parent, TIME is added at line 429 to the TIMESTAMP entry stored at 431. The reverse entry contains TIMESTAMP at 404 and is stored at 412. The [precedence block](https://github.com/apache/drill/blob/6d5d7cc27140963291e76eac72218b862aa6af45/exec/java-exec/src/main/java/org/apache/drill/exec/resolver/ResolverTypePrecedence.java#L35-L79) gives TIME 52 and TIMESTAMP 56. Either order selects TIMESTAMP.

The [patch](https://github.com/apache/drill/commit/357d0202cc6197921cfa50ccfcd39e2925362bce) removes TIME from the TIMESTAMP entry. With the old priorities this blocks one direction. The reverse is still allowed but loses the priority comparison. Moving TIME to 60 and TIMESTAMP to 54 makes the reverse win. Precedence alone produces the expected output asserted by the [new test](https://github.com/apache/drill/blob/357d0202cc6197921cfa50ccfcd39e2925362bce/exec/java-exec/src/test/java/org/apache/drill/TestImplicitCasting.java#L31-L40). Across the full domain the combined change alters this pair and TIME with TIMESTAMPTZ, in both orders.

### DRILL-2590

The [parent selection](https://github.com/apache/drill/blob/7b11e3e8fd5f0263e2165df413b36d48fdbcc0e1/exec/java-exec/src/main/java/org/apache/drill/exec/resolver/TypeCastRules.java#L811-L836) prefers BIGINT (30) over BIT (16). The [patch](https://github.com/apache/drill/commit/451bc5ae024defec4e2f61e6fc0c3886cd80ec4c) removes BIGINT from the BIT bucket. BIT remains in the BIGINT bucket. Both input orders still choose BIGINT. The only six unordered pairs whose result changes combine BIT with a character or binary type. The [regression test](https://github.com/apache/drill/blob/451bc5ae024defec4e2f61e6fc0c3886cd80ec4c/exec/java-exec/src/test/java/org/apache/drill/TestUnionAll.java#L359-L371) accepts an RPC exception. It does not assert which conversion was attempted or where the failure occurred. The observed message alone cannot establish that this resolver explains the fix. Other consumers and runtime input types remain open.

## Verification and limits

The [replay](atlas/cast_effects.pl) checks source and test blob identities, both caller lines, 28 target sets and 33 precedence entries per revision. It uses a direct translation of the two comparisons for each of 1,089 ordered type pairs. An independent expression selects the higher-priority type when the lower can be promoted and treats NULL and equal inputs specially. They must agree on every pair. The two middle combinations are artificial interventions. The inputs come from the failing cast, so treating them as the two union input types is a hypothesis. This is a static calculation. No Apache service, test or full query was executed. It does not reproduce the incident.

Use the [fourteenth inputs](fourteenth-inputs.md) with the two versions of the resolver, priority table and caller plus the patched test for each revision in the local mirror. The reader disables automatic Git downloads. In the CSV zero and one refer to the parent and fix, respectively. A zero membership line means absent. The changed count is relative to the parent over ordered pairs. The last column lists unordered pairs once.

```sh
perl atlas/cast_effects.pl "$W/fourteenth" | cmp - results/cast-effects.csv
FOURTEENTH_INPUTS="$W/fourteenth" prove atlas/type_rules.t atlas/cast_effects.t
```
