# Separating duplicated source trees and rotating observations

The [scope trial](scope-probe.md) keeps every file and method. The cloud worker verified the original graph digests before changing compiler grouping. We compared the instrumented build with all files in one compilation to the same files in path-based partitions. Treat the partitions as possible source layouts. No production class path is known.

[Reconciled counts](results/scope-audit.csv) · [Synapse edits](whole/results/synapse-scope/edits.csv) · [JDO edits](whole/results/jdo-scope/edits.csv)

| Measurement | Five Synapse trees | JDO-246 |
|---|---:|---:|
| Files | 13,425 | 2,529 |
| Methods | 79,215 | 23,324 |
| Variable declarations in syntax | 214,403 | 67,817 |
| Explicit call sites | 416,805 | 122,433 |
| Method declarations gaining a compiler symbol | 37,481 | 10,244 |
| Calls gaining a source target | 70,580 | 27,131 |
| Calls losing a source target | 437 | 0 |
| Calls changing source target | 2,711 | 9,810 |
| Unbound accesses together / separated | 69,022 / 15,946 | 17,493 / 8,729 |
| Edited methods changing distance | 0/28 | 2/2 |

All Synapse method binding gains were outside the main tree. Grouping by directory still left 273 duplicate type occurrences as counted by the probe across five trees. JDO retained two. In JDO both conformance-test methods acquired a call path of length two and a data path of length twenty. Keep these out of the production mechanism count. For each grouping the complete graph and the number of unbound accesses are recorded separately. A union of reachable method identities is safe for coverage. A walk spliced across incompatible versions could invent a route.

## Missing caller in SYNAPSE-887

The [eight controls](whole/results/synapse-scope/wrapper.csv) cover the full tree and its main partition with and without traceOrDebug recognition, with and without the exact caller. The compiler binds the call to Target.insert in all eight. Adding the spelling of the wrapper alone leaves the caller unobserved. Supplying the reviewed caller exposes a one-edge call even with the original spelling rule. None yields a data path to the edit. The reviewed caller is a post-hoc intervention.

## When log matches are common

[Source scanner](observation-probes.md) · [All 138 pairings](whole/results/literal-sites/cases.csv) · [Independent rotation check](results/literal-control.csv)

Every one of 70 historical parent trees was scanned in full. Among 45 reports from separate projects there are 20 with an edited method and no original logger. The scanner adds a unique logger in zero of those 20. Exception text supplies three unique candidates there. In the 19 with a rotation partner, unrelated reports from the same repository also supply three.

Across all 68 paired trees a uniquely matched logger occurs 19 times with the real input and 19 times with another report from the same repository. Ten trees have a match on both sides. **None of those ten has identical nonempty method sets.** A method match still helps distinguish where an event can occur. The match rate by itself cannot tell which report belongs to a tree or whether its method caused the fault. The exception figures are seven versus eight. A rotated match can correspond to a real site shared between versions.

```sh
perl atlas/scope_audit.pl | cmp - results/scope-audit.csv
perl atlas/literal_control.pl | cmp - results/literal-control.csv
```
