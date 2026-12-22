# Declaration and access checks on the difficult historical subset

The [breakdown](results/distant-coverage.csv) joins the [distance split](strict-depth.md) to the Git tree, graph, declaration and access tables by report and revision. It uses each complete pre-fix project with all matched observations. The same source can occur in multiple revisions. Every count here is over those occurrences.

| Measurement | 145 distant or disconnected reports |
|---|---:|
| Parsed Java files matching the manifests |193,181|
| Method declarations, bound to compiler symbols |1,947,041 of 1,985,890|
| Graph nodes and edges |40,017,597 and 53,208,831|
| Local, parameter declarations |1,984,468 and 1,840,680|
| Instance fields, static fields |486,906 and 327,448|
| Variable accesses with and without a linked symbol |13,041,937 and 401,897|
| Calls to source methods, other executables |4,729,909 and 2,588,249|
| Uncertain calls, unvisited calls |2,632,815 and 34,097|

Only 90 reports have a binding for every method. All 145 have both an unresolved access and an uncertain call. In 67 reports some explicit invocations were never scanned by the original visitor. Static fields belong to the defining class. An object field can connect two methods even when neither is on the other method's stack. A local may flow into a call, return, capture or object write. Existence of the declarations does not resolve the actual runtime values or prove a write reached a particular read.

## From syntax to a use

For 59 of the reports the [variable observer](whole/VariableCoverage.java) recorded syntax identities prior to attribution. It reconciles 2,341,289 variable declaration trees with 2,306,994 mapped trees and 34,295 without a variable symbol. None of the bound syntax trees was ambiguous or missing from the graph. The columns beginning with varSyntax use only the syntax_reports denominator, including in the combined row. The 86 earlier reports have no such measurement.

| Access kind on these 59 reports | Reads | Writes |
|---|---:|---:|
| Local |2,541,655|275,546|
| Parameter |1,380,257|6,311|
| Instance field |1,151,163|412,877|
| Static field |704,476|156,782|
| Unresolved, all kinds |175,622|13,703|

Among the 650 selected edits in 145 reports, the value walk reaches 45 edits in 24 reports within 24 edges. The receiver walk reaches 57 in 32. Removing the depth bound gives 98 edits in 36 and 171 edits in 58 respectively. The latter includes 40 reports with a [return-checked route](return-coverage.md). Counting a variable occurrence without proving a route would overstate what the graph can explain.

## Two concentrations worth testing

Four distant Synapse reports account for 31,584 of the 34,097 unvisited sites. They have 26,508 bound methods among 50,543 declarations. The [tree comparison](wave-funnel.md#synapse-needs-separate-source-identities) finds parallel versions under scratch. Three reports have no mixed call walk to the edit. The fourth, SYNAPSE-692, already has a reachable edit. A syntax count alone cannot show where the missing routes are.

JDO-246 accounts for 29,118 of the 34,295 unbound variable trees in the detailed subset. It has no unvisited call sites in the historical graph. It includes two conformance tests under a historical production rule, so it remains a diagnostic. The [prior attribution audit](whole/THIRTEENTH.md) identified duplicate top-level types. The [paired replay](scope-probe.md) tests whether changing compilation scope helps either symptom.

Drill accounts for 255,184 of the 255,702 parse diagnostics. Some files with Java extensions are [generator templates](drill-templates.md). The count includes all such paths. A parsed file is not necessarily a fully understood compilation unit.

Run from the atlas directory.

```sh
perl atlas/distant_coverage.pl | cmp - results/distant-coverage.csv
prove atlas/distant_coverage.t
```
