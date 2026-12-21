# When a correct method has the wrong explanation

[Full evaluation](whole/THIRTEENTH.md) · [Reviews of the nine primary reports](thirteenth-reviews.csv) · [Paths](whole/results/thirteenth/variable-census/paths.csv) · [Recount](results/thirteenth-witness.csv) · [Paired ranks](results/choice-thirteenth.csv)

Flow, context and the initialized prior all hit **4 of 9** under worst ties. Eight are needed. Removing cases with direct frame filename overlap leaves 3 of 8. The [wider frame parser](results/frame-thirteenth.csv) finds no further primary method matches. The 16 labels all exist. Only five reports have a reachable edit by value or receiver transfer even without a depth limit. The four others require a different signal. Removing every unreached method would discard all their edits.

## Follow two paths all the way to the patch

* [IVY-59](https://issues.apache.org/jira/browse/IVY-59) is a hit at rank 4. In the [parent](https://github.com/apache/ant-ivy/blob/1a3a2d84a800ee298765cc6aab4acfba7f4a36a2/src/java/fr/jayasoft/ivy/resolver/RepositoryResolver.java#L65-L82), line 67 passes a revision into a constructor. Its parameter rev feeds the instance field _rev. A getter returns the revision to BasicResolver line 197. The seven-edge witness starts on the successful resource branch. It returns immediately. The [changed branch](https://github.com/apache/ant-ivy/commit/4471aa88145d8d351c607bebf31a152db3af51e2) starts on the opposite outcome of the line 66 test. It checks the existence of the strategy's selected fallback resource. One invocation cannot both return at line 67 and evaluate the new check. The method is right, but this path cannot explain the patch within that invocation.
* [PARQUET-363](https://issues.apache.org/jira/browse/PARQUET-363) misses at rank 30. The log excerpt shows a successful count with parquet-mr **1.7.0**. The report concerns a later restriction on empty groups in **1.8.1**. The 24-edge value witness from GroupType starts with the group name, follows Type.name, schema access and a requested schema into a reader debug statement. The [repair](https://github.com/apache/parquet-java/commit/f203d809d7b94501a2e5409c667ba86206480f90) moves empty-group validation to writing. A name reaching a debug call cannot establish that the group is empty. Treating every example log as a mandatory step of a failing run would be unsafe here.

Other misses include a stale reuse marker, an original socket reference lost at upgrade, and a requested diagnostic that did not yet exist before a blocking fetch. The remaining miss JDO-246 changes two query conformance tests under tck20/src/java. Its two edits stay in the frozen evaluation. The prospective path policy excludes that layout from production labels and producer bonuses. All Java files remain graph inputs. Three of the nine reports have no mechanism assessment.

## Recheck the variable accounting

In one complete projection the compiler sees 1,479,033 variable declarations. It cannot bind 30,334 locals, 36,728 parameters and 34,072 fields. It maps 608,034 locals, 552,151 parameters, 78,700 static fields and 139,014 instance fields. Each count includes repeat appearances across revisions. The graph also has extra nodes, including implicit parameters.

Of 235 edited declarations, 75 have a value witness and 82 have a receiver-enabled witness. Among the latter, eight use a local declaration node, 39 a parameter and 18 an instance field. None use a static field. These counts overlap. A direct write-to-read edge can bypass the declaration node. A saved shortest path does not enumerate alternative paths. All five synthetic controls, including a static transfer and a shadowed name, behave as expected in both modes.

The [independent checker](atlas/census_check.pl) reconciles all 182 inventories, both modes for 470 target projections, origin lines, edge counts and operation types. It also checks matching names on store, load and use edges and verifies that the loop experiment preserves the recorded distances. These are structural checks. Even equal names and a valid chain of node IDs cannot establish runtime object identity.

```sh
perl atlas/census_check.pl | cmp - results/thirteenth-witness.csv
perl atlas/choice_check.pl thirteenth | cmp - results/choice-thirteenth.csv
perl atlas/frame_sensitivity.pl results/wrapped-thirteenth.csv | cmp - results/frame-thirteenth.csv
perl atlas/paired_replay.pl | cmp - results/paired-replay.csv
```

The [paired checker](atlas/paired_replay.pl) also verifies the [271 expanded projections](whole/FULL-ROOTS.md) and [712 logInfo builds](whole/LOGGER.md). On the 55 original reports without direct method contact, even choosing the best of eleven distances separately per report gives one through-tie hit and 14 optimistic hits. Those are hindsight bounds for those fixed rankings. They do not bound an algorithm using additional information.
