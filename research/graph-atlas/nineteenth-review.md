# Which method changed the behavior?

The registered primary score remains **1/6**, as does its comparator. The one Top 10 edit was a constructor containing an edited callback. Giving credit to the methods with their own changed lines or insertion gaps leaves **0/6** under both orders. That second number is a sensitivity analysis after scoring. All six reports stay in the denominator. The analysis changes no submitted predictions, masks, ranks or hit definitions for intake 19.

[Per-method review](results/nineteenth-roles.csv) · [IDs and names](results/nineteenth-edits.csv) · [Paired ranks](results/nineteenth-reviewed.csv) · [Scored edits](whole/results/nineteenth/evaluation/edits.csv) · [Input and coverage](nineteenth-audit.md)

| Report | Behavior evidence in the parent | Initialized | Registered | Agreement | Call / receiver distance |
|---|---|---:|---:|---:|---|
| COCOON-2076 | getBlockServletMap returns state from an old context | 194 | 92 | 30 | 1 / 2 |
| JOSHUA-287 | Two KenLM constructors move native initialization behind a helper | 36 | 64 | 73 | 4 / absent |
| WAVE-332 | createWavesViewToFilter returns a live personal view | 21 | 21 | 13 | 1 / 2 |
| WAVE-333 | apply constructs the per-user view from a different population | 20 | 14 | 14 | 2 / 30 |
| TRAFODION-5 | The only edited Java method has a spelling change | — | — | — | No reviewed behavioral Java target |
| GERONIMO-586 | Aggregate evaluation only | — | — | — | Unassessed |

Distances are minima over edits with the behavior role. A missing path is a property of the constructed graph and the selected starts. The review does not establish a unique necessary cause for each incident.

## Why the Wave hit changes

In [WAVE-333](https://github.com/apache/incubator-retired-wave/commit/bf77b3ac8a58199eb8a47210105bb207b58fbc6b), lines 63–108 of PerUserWaveViewSubscriber enclose an anonymous implementation of apply at lines 70–106. All 19 changed old lines and the single insertion gap within the constructor fall inside apply. The constructor (6357) ranks 9 and 10. The callback (6358) ranks 14 and 14. The old view depended on stored lookups. The revised view enumerates the in-memory waves, including waves that have yet to reach storage. The new enumeration API on WaveMap has no parent declaration. The other edit to Wave.getWavelet reads the same backing field previously returned by a getter.

[WAVE-332](https://github.com/apache/incubator-retired-wave/commit/fb18917c67d264e430ae91551de9bb1025ee0110) changes ownership of a returned object. Exact-path scoring places the method sixth and the data score places it eighth, while the registered primary combination puts it thirteenth. The [controlled trials](state-trials.md) test why the distinction matters. The fix is also the parent of WAVE-333. Treat these two reports as one repository cluster for inference.

## What changes outside Wave

* In [Cocoon](https://github.com/apache/cocoon/commit/6f90f0943b581eb37f5fec93a49cd10c7399e02e), graph distance is short even when the cached object belongs to a previous context. Neither timestamp nor object identity follows from that distance.
* In Joshua the scored method two calls away adapts use of a pool. Both changed constructors are four edges away. New helper code and class initialization work exceed what the old method universe can name. Calling this a two-edge success would conceal that difference.
* In [Trafodion](file-coverage.md), the Java graph contains the entire Java target set and still cannot point to the changed native identifier layout. A matched file in a repository inventory only establishes that the file exists.
* Two additional reports from renamed projects remain separate. CAUSEWAY-435 handles enum constants with per-value overrides. In CAUSEWAY-947 the patch changes the append interface, exception handling and builder construction. The available evidence does not establish which part matters to the failure.

## Fixing the label producer

[Patch audit](results/enclosing.csv) · [Independent check](atlas/enclosing.pl) · [Owner calculation](atlas/edit_owners.py) · [Label producer](atlas/remote.py) · [Compiler check](atlas/verify_remote.py)

The scan covers 228 historical cases, 14 primary cases from waves 17–18 and all 70 cases in wave 19, including reports with no method labels. Among 1,200 labels, 19 method spans in 16 reports strictly contain another labeled span. Eleven have some change of their own. Eight have only nested changes. This counts overlaps among supplied labels. It cannot detect a missing inner declaration.

The old producer credited every enclosing span that intersected a hunk. The new policy for wave 20 considers each changed parent line and each insertion gap. A gap after line k belongs to a method only if it covers both k and k+1. Retain every innermost matching span and leave ties between identical boundaries unresolved. A second change in the outer method restores its own credit. The producer saves excluded labels separately and keeps the original scores and graph universe. The compiler cross-check uses explicit per-line comparisons. Earlier waves keep their previous labeling. A future cohort using this change must disclose that eligibility may change. The 312-case audit keeps the historical selections fixed.

```sh
perl atlas/enclosing.pl "$W" | cmp - results/enclosing.csv
perl atlas/nineteenth_roles.pl | cmp - results/nineteenth-reviewed.csv
ATLAS_MIRRORS="$W" prove atlas/enclosing.t
python3 -Bm unittest atlas.test_edit_owners
```
