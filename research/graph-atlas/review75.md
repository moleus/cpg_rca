# Why an edit can be far from the observed failure

The [review notes](atlas/review75.tsv) record a hypothesis and one measurement that could test it for each of the 41 [historical failures](results/review75.csv) in 24 repositories. The last column of the case table links to the patch. Match the two tables by issue. All 41 were missed by ten earlier rankings. Each has a mixed call walk to at least one edit and no receiver path to any edit in the archived unlimited search. This selection favors difficult issues. The observations and code changes support possible mechanisms. They cannot establish production execution.

## What the log can and cannot distinguish

* [HAMA-950](https://github.com/apache/hama/commit/6a713aa60498ee0deec2337153f7e683a34221ff) reports a missing Commons IO package under a build profile. The patch moves that dependency in the POM. The sole Java target changes vertex setup and prints a value. Even a perfect Java lookup would leave the dependency change out of the answer.
* [IVY-257](https://github.com/apache/ant-ivy/commit/c040014b63a5ccd19ce18e7f346519136d99aa60) adds information before a download. This can identify which transfer timed out without curing the timeout. [FALCON-1969](https://github.com/apache/falcon/commit/004e612d48076b0e2022aeff5d01bb4bed4c8094) exposes additional server responses. [PIG-1591](https://github.com/apache/pig/commit/87e68e664d87917efefd82adf4d89564314b950b) propagates an error instead of reporting the end of iteration. These three diagnostic changes differ in whether they affect control flow.
* [DRILL-2758](https://github.com/apache/drill/commit/cc752c1a93750482f0a9f1abf13a2ea6ea2f53af) reports a live allocation at close. The patch moves writer cleanup ahead of two other cleanup calls. A value path would need lifetimes of the same resource. [QPID-7196](https://github.com/apache/qpid-broker-j/commit/9a862a93cc0ec1d44a95bc85cc1bd2932b007aab) changes when a process-wide property is written. [LENS-703](https://github.com/apache/lens/commit/784ed04eb5e2b0f5625a2cfde451699fe418b3f2) changes the persisted representation consumed in another operation. The latter two can cross invocations without a shared Java caller at failure time.
* [PIG-5383](https://github.com/apache/pig/commit/cb8624f248258110c9f6d8bd82adb98ba7930eb8) names the same method in a frame under another file stem. This was the only literal edited method name followed by an opening parenthesis in a recognized Java frame among these reports. [The next experiment](drift76.md) tests a possible correspondence using the inner class. Keep it separate from a genuine long-range diagnosis.

The primary interpretation per report is state or transferred context in 11, conversion in nine, guarded operations in eight, lifetime in seven, diagnostics in three and build configuration in one. Two remain uncertain. JUDDI-91 and ODE-65 contribute 113 and 48 labels respectively. A shared hypothesis does not assign causality to all 161 edits. None of these classifications selects candidates or drops a report.

## Independent checks on each stage

The [reader](atlas/review75.pl) compares the original labels, observation counts, complete graph receipts, earlier retrieval and saved first walks. Eighteen reports have neither a recognized non-suppressed exception header nor a recognized frame. A log line can still contain an exception. All 41 have at least one accepted log line.

| Evidence for an edit | Edits | Reports | Edits outside the two largest patches | Reports outside those patches |
|---|---:|---:|---:|---:|
| Declared and ranked | 248 | 41 | 87 | 39 |
| Also in earlier retrieval | 170 | 28 | 46 | 26 |
| Expression present | 247 | 41 | 86 | 39 |
| Mixed call walk within 24 edges | 201 | 41 | 80 | 39 |
| Same stored walk wholly in production code | 160 | 28 | 54 | 26 |
| Unlimited receiver walk | 0 | 0 | 0 | 0 |
| Distant Top 10 | 0 | 0 | 0 | 0 |

Rows are separate tests on the full inventory. For instance, missing earlier retrieval does not prevent a call walk. Clean paths are a subset of the recorded call walks. A path through test code does not establish that no alternative production path exists. [The cloud replay](whole/BRANCHES72.md) moved MASSEMBLY-333 into the first ten and lost four other reports in the parent population of 145.

Run `prove atlas/review75.t` for the public checks. For the private verification run `perl atlas/review75.pl "$W" > "$W/review75.csv"` and compare against the published case table. This verifies all 41 original field digests, counts allowed observations again, checks for name matches and compares each sole Git parent to the pinned pair without fetching blobs. The review used the published changes referenced by each verified fix. No report text or source archive is required for the public checks.
