# AD · Static call coverage on Apache Commons CLI 1.5.0

**Keep full-name lookup for declarations. Expose native concrete targets separately.** Both approaches found all 411 internal compile-time declarations in ordinary methods. Native edges exposed three concrete overrides at one abstract call. With two slots per call, keeping the declaration left room for one override. A separate concrete projection retained two. Runtime dispatch was unobserved.

**Keep descendant binding expansion experimental.** Its only additions over concrete direct edges were four candidates at two external calls. Neither site has evidence that any of those bodies ran. This one-release study measures declaration and candidate coverage only. It cannot establish historical ranking gains or runtime recall.

[Reproducible sample and changed sites](results/sample.md) · [Counts and budgets](results/metrics.json) · [Local costs](results/times.json) · [Checks](results/checks.txt)

## Sample and census

The 128-site sample contained **72 internal and 56 external** declarations. Lookup, direct and concrete direct each matched 72/72 internal declarations. None of the three changed sites landed in the sample. The full census below captures the difference.

| Source population | Count |
|---|---:|
| Explicit ordinary invocations in 23 main Java files | 845 |
| Outside the importer's ordinary callers, excluded before sampling | 9 |
| In scope, all matched to distinct CPG sites | 836 |
| Internal concrete declarations, fixed / potentially virtual | 118 / 292 |
| Internal abstract declarations, potentially virtual | 1 |
| External declarations, fixed / potentially virtual | 257 / 168 |
| Unresolved javac / missing or ambiguous location join | 0 / 0 |

Seven excluded invocations were in constructors and two outside methods. Eight of the nine had internal declarations. New expressions, constructor delegation, method references and implicit calls are outside the javac source frame. The graph contains 30 additional iterator-protocol calls, ten each of `iterator`, `hasNext` and `next`. None returned an internal candidate. They remain in graph counts and are excluded from source scoring. Virtual dispatch is unknown for 461 in-scope calls. The fixed category uses static, private, final, final-owner or explicit super calls. No application code was run.

[Oracle.java](Oracle.java) uses the JDK compiler's parse and analyze phases with annotation processing off. It records method declarations by source location and resolves invocations via Trees.getElement. All 254 declarations joined uniquely using path, inclusive end line and column, name and a binary-owner check. The graph's abstract flags agreed. Within that caller, [score.py](score.py) uses the invocation start line and column and name. The join was unique for 804 sites. For 32 chained calls with repeated starts and names, it paired ascending source end positions with inner-to-outer RECEIVER edges. It leaves inconsistent groups ambiguous. It never uses the candidate targets to break ties.

Sampling sorts the 836 sites by SHA-256 of UTF-8 seed `ad-2026-12-31`, one NUL byte and `relative/path.java:line:column` of the method identifier. Take the first 128 without replacement. Positions are one-based relative to the source root. The [anchors](results/sample.md) identify each invocation even on shared lines. The final three rows are a separate census of changes.

## What changes at the same cap

The [unchanged loader](https://github.com/moleus/cpg_rca/blob/f8bb418fc3eeb514f4b1dfc1fdce8040470fe3e8/builder.py#L24-L49) ingested 11,666 nodes and 78,254 edges. All 2,423 native CALL-to-METHOD edges matched the DOT multiset, with zero duplicate endpoint pairs. The graph contained 2,420 CALL nodes and 437 METHOD nodes. Excluding 133 external and 50 generated methods left **254 vertices** including three abstract declarations. Full-name collisions were zero both before and after filtering.

Among the 866 ordinary CPG calls owned by those vertices, 869 direct edges led to 455 external and 414 internal targets. Every call had native evidence. There were zero self-edges and zero unresolved fields. An external endpoint is distinct from a missing edge. The original [detector](https://github.com/moleus/cpg_rca/blob/f8bb418fc3eeb514f4b1dfc1fdce8040470fe3e8/src/offline/entrypoint.py#L81-L117) and [FLOW index](https://github.com/moleus/cpg_rca/blob/f8bb418fc3eeb514f4b1dfc1fdce8040470fe3e8/src/offline/flow.py#L616-L632) supplied the baseline. Its entire edge set matched the per-call lookup projection. This tests static candidate selection before traversal, with no change to roots, FLOW or FSM code.

Each row uses the same ceiling of **K = 2 per site**, with no padding. A pair identifies a call and a target METHOD ID. Edges collapse repeated pairs of caller and callee. The 254-vertex universe stays fixed. Active counts include any incident method. Deltas compare sets against lookup.

| Projection | Pairs | Added / lost | Sites with 2 | Target methods | Active | Edges | Static hits / 411 | Overrides / 3 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Lookup | 411 | 0 / 0 | 0 | 153 | 196 | 330 | 411 | 0 |
| Direct including abstract | 412 | 1 / 0 | 1 | 154 | 197 | 331 | 411 | 1 |
| Direct concrete | 412 | 2 / 1 | 1 | 154 | 196 | 331 | 410 | 2 |
| Concrete plus descendant bindings | 416 | 6 / 1 | 3 | 156 | 196 | 335 | 410 | 2 |

In each row, 81 call-site pairs collapse when deduplicated by caller and callee. All four policies matched 410/410 concrete declarations. The one lost declaration is abstract. The last column independently counts in-release concrete declarations satisfying javac Elements.overrides for this one invoked abstract method. These are possible implementations. No runtime labels enter the experiment.

* [Parser L156 C54](https://github.com/apache/commons-cli/blob/e81a871025cd2dd5bc1d3b473c3c495533e7b8f4/src/main/java/org/apache/commons/cli/Parser.java#L156) binds to [an abstract method](https://github.com/apache/commons-cli/blob/e81a871025cd2dd5bc1d3b473c3c495533e7b8f4/src/main/java/org/apache/commons/cli/Parser.java#L64). Native edges include that declaration and all three checked overrides. Lexical order selects [BasicParser](https://github.com/apache/commons-cli/blob/e81a871025cd2dd5bc1d3b473c3c495533e7b8f4/src/main/java/org/apache/commons/cli/BasicParser.java#L43) and [GnuParser](https://github.com/apache/commons-cli/blob/e81a871025cd2dd5bc1d3b473c3c495533e7b8f4/src/main/java/org/apache/commons/cli/GnuParser.java#L45) in the concrete row. [PosixParser](https://github.com/apache/commons-cli/blob/e81a871025cd2dd5bc1d3b473c3c495533e7b8f4/src/main/java/org/apache/commons/cli/PosixParser.java#L118) falls outside K = 2.
* [DefaultParser L420 C51](https://github.com/apache/commons-cli/blob/e81a871025cd2dd5bc1d3b473c3c495533e7b8f4/src/main/java/org/apache/commons/cli/DefaultParser.java#L420) and [Parser L294 C51](https://github.com/apache/commons-cli/blob/e81a871025cd2dd5bc1d3b473c3c495533e7b8f4/src/main/java/org/apache/commons/cli/Parser.java#L294) have an external Object declaration. Broad subtype expansion proposes [Option](https://github.com/apache/commons-cli/blob/e81a871025cd2dd5bc1d3b473c3c495533e7b8f4/src/main/java/org/apache/commons/cli/Option.java#L867) and [OptionGroup](https://github.com/apache/commons-cli/blob/e81a871025cd2dd5bc1d3b473c3c495533e7b8f4/src/main/java/org/apache/commons/cli/OptionGroup.java#L122) at each call. [Options](https://github.com/apache/commons-cli/blob/e81a871025cd2dd5bc1d3b473c3c495533e7b8f4/src/main/java/org/apache/commons/cli/Options.java#L324) is third. The four retained proposals provide no additional compile-time declaration hits.

[Projection logic](projection.py) uses CONTAINS ownership and excludes self targets. Lookup tests the scalar METHOD_FULL_NAME against the internal index. Direct follows only outgoing CALL edges to indexed METHOD IDs. Concrete removes direct AST ABSTRACT modifiers. Deduplicate IDs, prefer a matching field, then lexical full name. K = 1 gives exactly the lookup set for direct. Without a cap, direct returns 414 pairs, concrete 413 and expanded 419. Both uncapped direct variants include all three overrides.

The [CPG binding rules](https://cpg.joern.io/#binding) allow REF or a method-name field. All 712 binding nodes here had zero outgoing edges. For dynamic CPG calls the separate expansion follows strict subtypes of the field owner via INHERITS_FROM, then BINDS with exact name and signature and an unambiguous internal METHOD_FULL_NAME. It excludes abstract destinations. Binding alone produced 72 events at 24 sites, 30 distinct pairs before capping and 27 after. Of 30 distinct pairs, 24 already occurred in the uncapped concrete set. Combining both streams removed 66 repeated identities before capping, including 42 repeats within binding. This is a conservative accounting of repeated IDs. The subtype search itself is broad and lacks receiver-flow evidence.

## Inputs and repeat procedure

* [Commons CLI 1.5.0 release](https://commons.apache.org/proper/commons-cli/changes.html) dated 2021-10-23. [Release tag](https://github.com/apache/commons-cli/tree/e81a871025cd2dd5bc1d3b473c3c495533e7b8f4) resolves to `e81a871025cd2dd5bc1d3b473c3c495533e7b8f4`. All 23 Java files matched the Maven source JAR byte for byte. Its META-INF license matched the [Apache License 2.0 file](https://github.com/apache/commons-cli/blob/e81a871025cd2dd5bc1d3b473c3c495533e7b8f4/LICENSE.txt). See [NOTICE](https://github.com/apache/commons-cli/blob/e81a871025cd2dd5bc1d3b473c3c495533e7b8f4/NOTICE.txt).
* [Joern v4.0.722](https://github.com/joernio/joern/releases/tag/v4.0.722), tag commit `e62206ac5f0e7e2e14402125f5aee2bd683159c1`. The Linux x86-64 asset matched the GitHub release digest. [run.py](run.py) pins and checks both input hashes and the license hash.
* [Importer f8bb418fc3eeb514f4b1dfc1fdce8040470fe3e8](https://github.com/moleus/cpg_rca/tree/f8bb418fc3eeb514f4b1dfc1fdce8040470fe3e8) is extracted via git archive. Only experiment scripts, aggregate results and source links are published. All source inputs, intermediate graphs and compiler records stay local.

Use Linux x86-64, Python 3.12.14, Git, curl, unzip and OpenJDK 21.0.13 including jdk.compiler. The release POM targets Java 7. The local compiler did not support `--release 7`. The analysis used Java 21 defaults and completed with zero errors. This can affect library resolution. Run from this directory in a checkout with the base commit available. For a detached copy, append `--repo /path/to/cpg_rca` to the final command.

```sh
work=$(mktemp -d)
python3 -m venv "$work/venv"
"$work/venv/bin/python" -m pip install networkx==3.6.1 pydot==4.0.1 pyparsing==3.3.2
curl -fsSL https://repo.maven.apache.org/maven2/commons-cli/commons-cli/1.5.0/commons-cli-1.5.0-sources.jar -o "$work/commons-cli-1.5.0-sources.jar"
curl -fsSL https://github.com/joernio/joern/releases/download/v4.0.722/joern-cli-linux-x86_64.zip -o "$work/joern-cli-linux-x86_64.zip"
"$work/venv/bin/python" -B run.py "$work" "$work/run"
```

[run.py](run.py) checks the archives before extraction, builds with JAVASRC and default overlays (base, controlflow, typerel, callgraph, dataflowOss), exports all DOT, runs javac and imports the full DOT. It compares metrics and sample byte for byte with the saved files. To run the eight [graph and sampling controls](test_experiment.py) after extraction, use `PYTHONPATH="$work/run/base" "$work/venv/bin/python" -B test_experiment.py -v`.

## Cost and limits

The recorded run used a fresh Linux x86-64 cloud machine with a four-CPU quota and 16 GiB memory limit. Java used four active processors and a 5 GiB heap ceiling. Two independent CPG builds and full imports overlapped on that machine. Their metrics and sample links matched byte for byte. Timings are local observations with contention. The first loader took 280.324 s. The second took **267.710 s** for 7,048,223 bytes, roughly ten times the Joern parse time.

| Second run, timed stage | Wall seconds | Peak RSS KiB |
|---|---:|---:|
| Joern parse including default overlays | 26.497 | 598,356 |
| Whole DOT export | 5.712 | 202,448 |
| Import including edge checks and local JSON staging | 269.970 | 203,628 |
| Reload staged graph, project, join and report | 2.091 | 106,328 |

[timed.py](timed.py) uses a monotonic wall clock and Linux wait4. Peak RSS is the largest reported process high-water mark. Concurrent JVM memory may be higher. Downloads, unpacking and the separate javac invocation are outside these stages. Both builds reported one CFG catch-order fallback warning. The measurements use CALL and containment edges. No CFG paths are reconstructed. The most useful follow-up would test other releases with more abstract and interface calls, while preserving declaration identity and candidate provenance separately.
