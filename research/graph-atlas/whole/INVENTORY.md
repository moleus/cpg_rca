# What is complete in these graphs?

[736 independent parent and build rows](results/source-audit.csv) · [Totals](results/source-counts.csv) · [Ninth manifests](results/ninth/git-census.csv) · [Tenth manifests](results/tenth/git-census.csv) · [Verifier](inventory.py)

The build covers the tracked Java source scope in each of 736 different pre-fix snapshots across 60 repositories. Repeated files in different snapshots count repeatedly. There are 736 distinct Java manifests and 733 distinct serialized graph digests. The 15 Sqoop examples and 89 sampled controls already belong to these inputs. Never add them again. Counts aggregate construction work, while ranking benchmarks have different inclusion rules.

| Group | Snapshots | Java entries | Source methods | Value nodes | Expression edges |
|---|---:|---:|---:|---:|---:|
| Historical |313|727,103|6,223,720|146,943,596|201,439,782|
| Eighth |28|38,444|492,233|9,570,579|12,202,773|
| Ninth |215|137,749|1,431,623|32,399,913|42,334,594|
| Tenth |180|167,894|1,677,003|40,473,491|55,848,466|
| Total |736|1,071,190|9,824,579|229,387,579|311,825,615|

All Git Java entry counts agree with the parsed counters. The verifier compares source manifests, totals, graph digests across both root profiles on the new groups and all invocation partitions. Of 59,873,631 explicit invocation sites, 27,194,443 resolve to a source method and 17,232,349 to another symbol. 15,388,075 remain uncertain and 58,764 are outside the expression visitor. The separate method link count is 26,690,045. An initializer can lack an explicit caller. A parsed file can still contain syntax errors. There are 7,188 syntax diagnostics in 173 snapshots and 19,829,871 attribution diagnostics. Many unresolved symbols can arise from the same unavailable dependencies. Diagnostic counts cannot estimate the fraction of true runtime dependencies lost.

## Three different inputs with exactly the same recorded graph as their pair

The observed equalities follow from comparing the graph records. The Git trees and source manifests differ. For each pair, the complete tracked Java diff affects one file. These are concrete limits of the current representation.

* [LENS-300 and LENS-348](https://github.com/apache/lens/compare/deb47dc310f97f5bac0b8584e3f29774df53ac01..ec0c8579fffe8dc0b1f572be7af81d319ff5067f) differ by synchronized on two method declarations in QueryExecutionServiceImpl. The graph lacks lock semantics.
* [FALCON-1047 and FALCON-1050](https://github.com/apache/falcon/compare/f66b0b9f16c2228ea0c14a2245236f9d319a4744..23b325221b4758e1eb5df75726382f5025b162cb) differ in the RestConstants argument passed to reRunCoord at OozieWorkflowEngine line 812. The identities of those alternatives are absent from this projection.
* [FALCON-1716 and FALCON-1754](https://github.com/apache/falcon/compare/32f1da60c410e1605b791dc34e10b2a0ef0df11a..a86ddb0bd1c0f0e21ace590cc65f27f673cb7875) differ in the SQL validation string in FalconJPAService line 142, changing an entity count to a constant query. The serialized graph omits the literal contents.

These changes are differences between the inputs for separate reports. They need not be the fixes under evaluation. An equal graph digest checks this abstraction's stability. It cannot certify identical runtime behavior or identical lexical features. Future controlled extensions can record method modifiers, qualified member identities and normalized literal changes separately, then test them under the same review budget.

Run python3 -B inventory.py from whole. To regenerate the final two Git ledgers, append --census ../results. To inspect any pair locally use git diff with the two explicit parent revisions followed by -- '*.java' in the corresponding Apache mirror.
