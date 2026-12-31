# Which Java method would a call reach?

A synthetic regression experiment for [cpg_rca at f8bb418](https://github.com/moleus/cpg_rca/tree/f8bb418fc3eeb514f4b1dfc1fdce8040470fe3e8). No changes to the builder. The question is whether resolving a call by its full name discards body candidates that are already present elsewhere in the graph.

**Finding.** On 17 ordinary call sites, the full-name rule found 14 of 22 observed (site, source body) pairs. Direct Joern edges found 19 at the same two-candidate ceiling. A candidate rule using virtual bindings and excluding abstract methods found 20. The other three calls invoke functional interfaces and are reported separately.

## What was measured

[Calls.java](fixture/Calls.java) is the only frontend input. It has 20 marked invocations and three marked reference expressions. All are original toy cases. There are no historical incidents, production traces, real pre-fix examples or fix labels. The actual tools and the repository code ran against this synthetic fixture. These results measure resolution on this fixture only. They give no estimate of ranking quality on real RCA cases.

1. [Extract.scala](Extract.scala) runs Joern's Java source frontend with `createCpgWithOverlays`. The observed overlays were base, controlflow, typerel and callgraph. It reads outgoing `CALL` edges to `METHOD` directly through `_callOut`, and `REF` edges from `METHOD_REF` through `_refOut`. No `.callee` resolver is involved. It records `METHOD_FULL_NAME` independently. No extra type-recovery, dataflow or console passes were added.
2. [candidates.py](candidates.py) saves the projected graph and ranked pools. Only Joern fields, topology and marked source lines enter this phase. Case IDs are ignored by ranking. There is one non-operator call or method reference per marked line. Missing or duplicate observations fail the extraction check. The fixture and rules are exploratory and designed together. No held-out split or threshold search was used.
3. [Oracle.java](Oracle.java) uses `JavacTask.analyze()`, `Trees.getElement` and `Types.erasure` on each marked expression. Identity is the declaration owner, name, erased return and erased parameter types. This tests static binding, including overload selection. See [Trees](https://docs.oracle.com/en/java/javase/21/docs/api/jdk.compiler/com/sun/source/util/Trees.html), [JLS 15.12](https://docs.oracle.com/javase/specs/jls/se21/html/jls-15.html#jls-15.12) and [JLS 15.13](https://docs.oracle.com/javase/specs/jls/se21/html/jls-15.html#jls-15.13).
4. [Observe.java](Observe.java) supplies receiver values outside the frontend input. The first source body reached returns its actual stack frame's owner, method and runtime descriptor through a common helper. For bridge and functional-interface calls, this witnesses the delegated source body. Synthetic JVM adapter frames are outside that target definition. The 29 executions produce 28 distinct site/body pairs. Repeated observations of one pair are counted once. Unobserved candidates may be valid for other inputs.
5. [score.py](score.py) joins the frozen rankings to these observations. Full regeneration in a second run reproduced all seven saved output files byte for byte.

## Compiler agreement

All rows here are uncapped. A hit includes the compiler declaration somewhere in the set. Exact means the set contains only that declaration. Ambiguity counts sites with more than one distinct target.

| Evidence | Covered | Hit | Exact | Ambiguous | Matched / returned edges or fields |
|---|---:|---:|---:|---:|---:|
| CALL full-name field | 20/20 | 19/20 | 19/20 | 0 | 19/20 |
| CALL → METHOD | 20/20 | 20/20 | 15/20 | 5 | 20/27 |
| METHOD_REF → METHOD via REF | 3/3 | 3/3 | 3/3 | 0 | 3/3 |

A potential dynamic target may be a valid extra edge. The 20/27 ratio measures agreement with a single declaration. It cannot establish that the other seven edges are erroneous. For the graph distinction see the [CPG specification](https://cpg.joern.io/#callgraph) and the [pinned Joern overlay sources](https://repo.maven.apache.org/maven2/io/joern/x2cpg_3/4.0.722/x2cpg_3-4.0.722-sources.jar) in `layers/CallGraph.scala` and `passes/callgraph/`.

## Source bodies at K = 2 per site

The same maximum of two distinct candidates applies to each policy. Short lists stay short. Rank concrete internal methods first, then the exact full name, then lexical order. The latter is arbitrary and can change which implementation survives a rename. Counts use the same sites in all rows. Uncapped results are diagnostics only.

| Policy | Ordinary hits / 22 | Returned | Covered / 17 | Ambiguous | Exact sets / 17 | Functional-interface hits / 6 |
|---|---:|---:|---:|---:|---:|---:|
| `fullname` | 14 | 16 | 16 | 0 | 11 | 0 |
| `call` | 19 | 22 | 17 | 5 | 12 | 0 |
| `binding` | 20 | 21 | 17 | 4 | 14 | 0 |
| `local` | 20 | 21 | 17 | 4 | 14 | 5 |

- `fullname` resolves the field in the internal method index and excludes self-calls. The public [README](https://github.com/moleus/cpg_rca/blob/f8bb418fc3eeb514f4b1dfc1fdce8040470fe3e8/README.md#L33-L41) describes DOT ingestion and entrypoints. [EntrypointDetector](https://github.com/moleus/cpg_rca/blob/f8bb418fc3eeb514f4b1dfc1fdce8040470fe3e8/src/offline/entrypoint.py#L81-L117) uses CONTAINS and the field. [MethodConstructor](https://github.com/moleus/cpg_rca/blob/f8bb418fc3eeb514f4b1dfc1fdce8040470fe3e8/src/offline/method.py#L304-L322) reads the field from AST calls. [EntrypointFlow](https://github.com/moleus/cpg_rca/blob/f8bb418fc3eeb514f4b1dfc1fdce8040470fe3e8/src/offline/flow.py#L308-L322) expands matching internal names.
- `call` keeps internal direct edge targets. Without the cap, raw Joern edges contain 20/22 ordinary observed pairs in 24 returned, plus 0/6 delegated functional-interface pairs in three returned.
- `binding` unions those candidates with the field and, for dynamic dispatch, matching name/signature bindings on the owner and its subtypes. It keeps only non-abstract internal methods. The added links are derived candidates. See the [Java frontend sources](https://repo.maven.apache.org/maven2/io/joern/javasrc2cpg_3/4.0.722/javasrc2cpg_3-4.0.722-sources.jar) in `util/BindingTable.scala`.
- `local` additionally follows a functional-interface receiver identifier to its local via REF. In this straight-line fixture it requires exactly two uses of the local, a prior direct assignment from a METHOD_REF and a unique referenced method. It expands the reference's virtual slot. This narrow association does not model reassignment, aliasing, control-flow dominance or escaping functions.

**Paired comparison.** On ordinary calls, `fullname` to `call` increased matched pairs at four sites, decreased them at zero and tied at 13. `call` to `binding` improved one more site and tied at 16. The local rule improved all three functional-interface sites over bindings alone. Across both groups, `fullname` found 14/28 pairs in 19 returned, `call` 19/28 in 25, `binding` 20/28 in 21 and `local` 25/28 in 26. The combined comparison gained 11 pairs and lost none, with eight improved sites and 12 ties. These are counts on related cases with different list occupancy, without a significance claim.

## Cases to inspect

| Site | Observation |
|---|---|
| `inherited` | The field names Child.inherited, an external stub. The raw edge and compiler point to Base.inherited. |
| `interface` | Four raw targets include the abstract declaration and three implementations. The cap excludes Gamma. The same happens at `sam_bound`. |
| `erased` | Both javac and the single CALL edge identify MapOne.map(Object). Text has a matching erased binding to Text.map(String). Removing that slot removes the recovered body. |
| `covariant` | Base.view() returns CharSequence. The Child override returns String. Even the binding rule misses the Child body. Both this and the generic case generated compiler bridges. |
| `child` | The raw edge set also contains Base.serve for a Child receiver. That body was unobserved here. The separate `super` case correctly reaches only Base.serve. |
| `object`, `string`, `widen`, `boxed`, `varargs` | All five are singleton matches. The runtime String passed as Object still uses the Object overload. The int literal selects long. |
| `ref_*` and `sam_*` | All three references bind correctly. The later one-hop calls lead to functional-interface declarations. Removing the local links loses all five recovered delegated pairs. |

A small next test for RCA is to keep the declaration and candidate bodies separately, then check whether the added bodies lead to observed log sites in chronological, held-out pre-fix snapshots. The recovered bodies alone cannot establish that link.

## Reproduction

Run from this directory. The offline checks use only Python and saved measurements.

```sh
python3 -B -m unittest -v test_measurements.py
```

For full regeneration use OpenJDK 21 with the compiler module, Scala CLI on PATH and Python 3.11+. The runner uses a fresh output directory and checks every saved file. Scala CLI downloads the pinned frontend and dependencies from Maven Central and the Gradle release repository. Use a clean environment with normal JVM proxy settings if needed.

```sh
python3 -B reproduce.py rerun
```

The optional repository check uses the unmodified three public Python files at base `f8bb418fc3eeb514f4b1dfc1fdce8040470fe3e8` and verifies their SHA-256 values before loading. Run the following in a checkout of this branch using a virtual environment. For a standalone archive substitute the path to a matching checkout for `../../..`.

```sh
python3 -m pip install networkx==3.6.1
python3 -B repo_check.py ../../.. results
```

This exercised both modules on all 20 sites, one at a time. Both agreed with `fullname` on 20/20. The projection preserves measured CALL and CONTAINS edges and contracts the AST to one hop with quoted DOT-style attributes. It does not test the DOT parser, full CFG, entrypoint selection, log matching or FSM. No service data is required.

Tested with Python 3.12.14, OpenJDK and javac 21.0.13, Scala CLI 1.20.0, Scala 3.9.0, Joern javasrc2cpg and x2cpg 4.0.722, codepropertygraph 1.7.79, ujson 4.4.3 and NetworkX 3.6.1. Seven offline tests passed, including order invariance and two evidence-removal checks.

[Raw graph projection](results/graph.json) · [Ordered pools before truncation](results/pools.json) · [Compiler](results/javac.tsv) · [Witnesses](results/observed.tsv) · [Bridges](results/bridges.txt) · [Paired counts](results/paired.tsv) · [Metrics](results/metrics.json). Each policy cell in the paired table is matched / returned. The observed column supplies the separate recall denominator.
