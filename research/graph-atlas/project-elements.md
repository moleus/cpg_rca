# Element paths and constructor order

Exploratory extension after opening the [41-case results](tenth-results.md). The two [motivating examples](tenth-review.md) already have paths under the existing policy. A more faithful explanation need not change their ranks. This experiment measures the incremental effect of two relations and preserves the earlier graph digests and distances.

* The [visitor](runtime/Carriers.java) traces collection elements from add through addAll, returns, local definitions and arguments into get or an enhanced for loop. It requires compiler-resolved collection methods. It keeps different declarations apart when no compatible alias path exists. It ignores indexes, arbitrary aliases, clearing, some ordering and object identity. A prior add followed by clear is a deliberate counterexample.
* A constructor can publish this to another constructor before assigning a blank final reference field. The reader needs to call the matching accessor on that parameter. Check a single-return accessor or the corresponding Lombok getter annotation. Add a path from the publishing call to the getter, separately from any ordinary field edges. An edge indicates a possible early read. It does not remove a false path through a later write or prove execution order on every branch.

Use the same historical roots, unlimited receiver traversal and score increment of 0.32 divided by three plus distance. Compare the original traversal, virtual dispatch, dispatch plus elements, dispatch plus publication, then both. For each primary case read every tracked Java file, verify its manifest, graph digest and every original unrestricted distance. Retain all candidates and score ties at the worst rank. The [runner](atlas/element_paths.py) checks predictions against labels only after traversal. The tests execute small original Java fixtures. Project sources undergo compiler analysis with annotation processing disabled.

## Cloud replay

The [completed replay](whole/ELEMENTS.md) includes the compiler controls, ranking results and the ceiling imposed by the distance bonus. See also the [separate historical comparison](whole/PAST-RANKING.md).

This checkpoint defines the experiment. No outcome is credited until the compiler checks, positive and negative controls and full replay pass. Reuse the [cloud cache](tenth-project.md#replay) and its original build metadata. Set RUN to a disposable working directory separate from source and published tables.

```sh
export ATLAS_INTAKE=tenth
python3 -Bm atlas.element_paths "$W" --probes
python3 -Bm atlas.element_paths "$W"
ATLAS_INTAKE=ninth python3 -Bm atlas.element_paths "$W"
```

Per-case compressed projections in RUN/carriers are resumable only when build identity and content agree. Keep the compact build, probe, rank and distance tables.
