# Secondary checks on an existing graph

These checks follow the original Sqoop measurements. Keep them separate from the first source comparison. No test or fix label enters extraction.

* Before attribution, walk each Java syntax tree and give each visited occurrence a parent ID, tree kind and span. Hash this stream. Module descriptors are parsed separately. Check that the number of roots equals the Java inventory and that every other syntax occurrence has one parent. Enumerate pre-analysis invocations and object creations with file, line, enclosing declaration and arity. Reconcile this independent inventory with the original pass. For a missed site attempt to retrieve the compiler-resolved source declaration by its stored TreePath, then record a separate call edge or an explicit unknown. Never infer a unique target by name. No guessed argument links are created for missed sites.
* Distinguish path feasibility from connectivity. A shared formal parameter can connect a value supplied by one caller to the result used at a different call site. Record site IDs on argument and return links. Search backwards over the original receiver edges to depth 24. When entering a callee through a return, push its call site. On crossing an argument back to a caller, pop only the same site. Allow any caller if there is no pending site. A load or store crosses a heap boundary, clearing the stack because earlier writes need not share the reader's call stack. Do not change roots. Cap the search at 500,000 node and stack states. Mark capped cases separately. Compare the same 0.08 rank bonus. An incomplete search cannot prove non-reachability.
* Check a hand-verifiable false route between two calls to an identity function, a true same-call transfer, two distinct instances, a read before a field write, an array element and an interface dispatch. Do not read the public labels while constructing the checks. Look for failure modes rather than claiming that a static path proves a runtime defect.
* On the 28 known reports, repeat the full-file build and verify the original graph digest before attributing a difference to search. Report pure syntax and confirmed source-call coverage, path changes, Top-10 gains and losses and any limits. These are exploratory checks. No independent new incidents.

## A false witness to the right method

For [TOMEE-4295](https://issues.apache.org/jira/browse/TOMEE-4295) the original ten-edge path from a changed method to a log disappears. A separate complete dump at parent 3bfb14b859b2fbb86d1ec82433048e5e48406cab reproduced the digest and both conflicts in the [edge audit](results/tomee-site.csv). Run `python3 -B inspect_site.py` after the build to repeat it.

* At [TomEEMicroProfileListener:96](https://github.com/apache/tomee/blob/3bfb14b859b2fbb86d1ec82433048e5e48406cab/tomee/tomee-microprofile/mp-common/src/main/java/org/apache/tomee/microprofile/TomEEMicroProfileListener.java#L96) the argument enters error at site 842610. The traversal leaves via info at site 713364 in [CxfRsHttpListener:1107](https://github.com/apache/tomee/blob/3bfb14b859b2fbb86d1ec82433048e5e48406cab/server/openejb-cxf-rs/src/main/java/org/apache/openejb/server/cxf/rs/CxfRsHttpListener.java#L1107).
* Inside the logger, the argument flows into getMessage at [line 537](https://github.com/apache/tomee/blob/3bfb14b859b2fbb86d1ec82433048e5e48406cab/container/openejb-core/src/main/java/org/apache/openejb/util/Logger.java#L534-L538), site 250230. Its supposed result returns to [line 595](https://github.com/apache/tomee/blob/3bfb14b859b2fbb86d1ec82433048e5e48406cab/container/openejb-core/src/main/java/org/apache/openejb/util/Logger.java#L593-L598), site 250315. Both transitions cannot represent matched calls on one stack. This rules out the specific path. Other paths through shared state remain possible.

## Executable probes

Run `python3 -B probes.py` to compile only the authored snippets and run each in two fresh JVMs. The [observations](results/probes.csv) expose both false routes and missed routes. For example, two calls to identity produce a false transfer through the shared formal. Matching the sites removes it and keeps the single-call case. Distinct instances, a read before a write, an ignored argument, equal branch outputs and cancellation still yield paths without changing the observation. Interface dispatch, writing an array element and indirect exceptions change the output but have no route. These cases are chosen to exercise mechanisms. They give no estimate of real-world error rates.

## Additional edges, first test

The peer [additional-edge implementation](../project-overlay.md) at 02acb5f compiled on OpenJDK 21. The [28 fixture observations](results/overlay-probes.csv) preserve the earlier 20 digests and outputs. Of the original three misses, array writes recover array_store in four steps, virtual calls recover dispatch in six and exception control recovers indirect_exception in eight. All three are constructed positive examples. The extended control group still exposes spurious routes after overwriting a cell, reading it before writing, and invoking a different implementation. Other literal slots, other arrays, an overload and an incompatible handler remain disconnected. This JVM check provides no evidence yet of a better ranking on project code.

## Additional edges on all 28 real parents

Replayed the three [peer additions](../project-overlay.md) at 02acb5f and checked all 280 ranks independently using verify_overlay.py. The experiment keeps the same roots, source files and compiler graph as the full eighth replay. It uses unrestricted depth. The comparable original receiver search reaches 14 fixes at unrestricted depth and nine through 24 hops. Project totals count each method once per case. See the [summary](results/overlay-summary.csv), [cases](results/overlay-ranks.csv) and [distances](results/overlay-distances.tsv.gz).

| Rule | Reached methods | Reached targets | Reports with a path | Top-10 |
|---|---:|---:|---:|---:|
| Original unrestricted |72,969|31|14|8|
| Array cells |75,110|31|14|8|
| Exception handlers |73,238|31|14|8|
| Overrides |106,431|44|17|8|
| All three |106,776|44|17|8|

The same eight hits survive in the expanded pool and the original pool for every rule. With all three additions SQOOP-481 improves from rank 114 to 40, SQOOP-3082 improves from 10 to 7, and TAP5-2249 from 670 to 433. The latter gains a 25-step path and the reached set expands from 261 to 6,620. In SQOOP-1400 the best distance remains ten but the expanded rank falls from 207 to 230. The three extra cases with a route are also the only new ones for overrides alone. The extra feasibility assumptions and large number of new candidates preclude treating these as confirmed runtime paths.
