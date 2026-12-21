# Does recognizing logInfo improve method localization?

[Replay](logger_replay.py) · [Paired cases](results/logger/cases.csv) · [Edited methods and paths](results/logger/targets.csv) · [Summary](results/logger/summary.csv) · [Original twelfth experiment](TWELFTH.md)

**The flag adds 38 recognized calls in the all view, giving eight more reports a log starting point. None of the four requested Top 10 decisions changes in any of 178 reports, including the 26 primary cases.** This is a retrospective diagnostic using the same evidence, patches and rankings as the twelfth study.

## Paired design

The 178 reports contribute 712 projections. Each report has two views, each run with the flag off and on. The frozen primary subset has 26 reports and 61 edited methods. Both projections use the entire pre-fix Java tree, including tests and examples. The earlier selection of files used to fit the initialized prior stays frozen.

* `prior` uses the first six matched log methods and ten matched frame methods, without line locations.
* `all` uses the entire archived twelfth input for that parent, including the saved lines.
* The flag recognizes a call named `logInfo`, ignoring case, inside a declaration that already has the log role. It preserves the input list, method roles, static graph, candidate pool, prior scores and patch labels. A match does not establish that this call produced a particular observed message.

The two views are paired measurements of the same reports. Each arrow below compares flag off with flag on **within** a view. Counts of calls, declarations and edits include repeated code in different revisions.

## Primary results

| Measurement | Prior | All |
|---|---:|---:|
| Matched log methods | 50 → 50 | 54 → 54 |
| Recognized calls | 145 → 169 | 145 → 174 |
| Matched declarations owning a call | 33 → 49 | 33 → 53 |
| Matched declarations without a call | 17 → 1 | 21 → 1 |
| Reports with a recognized log call | 19 → 26 | 19 → 26 |
| Matched frame methods | 47 → 47 | 163 → 163 |
| Unique edits with expressions | 61 → 61 | 61 → 61 |
| Edits reached from logs alone | 10 → 11 | 10 → 11 |
| Edits reached by values | 9 → 9 | 10 → 10 |
| Edits reached with receiver edges | 15 → 16 | 16 → 17 |
| Edits reached with unlimited receiver traversal | 23 → 24 | 23 → 24 |
| Reports reached with receiver edges | 8 → 9 | 9 → 10 |
| Reports reached with unlimited receiver traversal | 10 → 11 | 10 → 11 |

The primary candidate pool contains 139,216 method occurrences per view in both arms. The flag adds calls in eight reports. CONTINUUM-1217, CONTINUUM-1219 and CONTINUUM-1513 each gain one. MRELEASE-364, MRELEASE-618 and MRELEASE-697 gain four, two and four. MRELEASE-1037 already has one call and gains a second. MRELEASE-1022 gains ten in prior and fifteen in all. The other 18 primary reports are unchanged controls in both views.

The remaining matched declaration without a recognized call is in PHOENIX-4960. In PhoenixIndexFailurePolicy the outer handleFailureWithExceptions encloses an anonymous class. Its run method owns the four logging calls inside that region. A second matched method in IndexManagementUtil owns two. Counting every log in the outer source span would double-count the nested calls.

| Top 10 out of 26 | Prior | All | Gains / losses in each view |
|---|---:|---:|---:|
| Initialized | 8 → 8 | 8 → 8 | 0 / 0 |
| Distance | 8 → 8 | 8 → 8 | 0 / 0 |
| Stored | 10 → 10 | 11 → 11 | 0 / 0 |
| Supplied | 10 → 10 | 11 → 11 | 0 / 0 |

All four rankings use worst ties. A missing rank counts as a miss. The difference between ten and eleven hits for stored and supplied already exists with the flag off. In each view the distance rank improves from 63 to 53 in MRELEASE-1022 and worsens from 206 to 207 in MRELEASE-1037 and from 55 to 57 in MRELEASE-697. In the latter two reports the edit distances stay fixed while competitors change. Initialized, stored and supplied retain every primary rank. The original 80% target requires 21 hits.

### The new path crosses call sites

The sole primary edit with a changed path is MapVersionsPhase.execute in MRELEASE-1022. It gains a 23-edge receiver route in both views. The value-only walk still misses it. The distance rule adds `0.32 / (3 + 23)` to its initialized score. No additional primary edit gets a stored or supplied promotion.

The route enters [ReleaseUtil.getRootProject](https://github.com/apache/maven-release/blob/f3f5c071c47491ee1c7b8697ca67c5f71cdf1002/maven-release-manager/src/main/java/org/apache/maven/shared/release/util/ReleaseUtil.java#L67-L79) from [MapVersionsPhase line 110](https://github.com/apache/maven-release/blob/f3f5c071c47491ee1c7b8697ca67c5f71cdf1002/maven-release-manager/src/main/java/org/apache/maven/shared/release/phase/MapVersionsPhase.java#L110) and returns to a different invocation in [AbstractScmCommitPhase line 265](https://github.com/apache/maven-release/blob/f3f5c071c47491ee1c7b8697ca67c5f71cdf1002/maven-release-manager/src/main/java/org/apache/maven/shared/release/phase/AbstractScmCommitPhase.java#L265-L277). It continues through an unresolved receiver to [ScmCommitDevelopmentPhase.logInfo at line 87](https://github.com/apache/maven-release/blob/f3f5c071c47491ee1c7b8697ca67c5f71cdf1002/maven-release-manager/src/main/java/org/apache/maven/shared/release/phase/ScmCommitDevelopmentPhase.java#L82-L88). One invocation cannot return to both callers. This shortest witness therefore overstates what can be inferred about runtime value flow. Other paths may exist.

## Full intake and controls

The [primary checkpoint](https://github.com/moleus/cpg_rca/commit/ec8c452c7ec5b82e74186382519e505618c390e8) is included in these 178 reports. It contributes 26 of them. The 11 repositories contain 140,305 Java file occurrences and 1,733,071 methods across pre-fix trees. All 615 edited declarations match uniquely and 611 contain expressions. All 356 flag-off streams reproduce the compressed SHA-256 values in the [original graph ledger](results/twelfth/graphs.csv). All 356 flag-on streams retain the corresponding graph digest and inventory.

Ten reports in two projects gain calls in each view. The other 168 reports per view are unchanged controls after exclusion of the new counters. Only 71 of the 178 reports have any matched log method. The change gives each of those 71 at least one recognized call. It cannot supply log locations for the remaining 107. Each of the 615 edits keeps its role, including methods already matched by an observation.

| Measurement | Prior | All |
|---|---:|---:|
| Matched log methods | 136 → 136 | 159 → 159 |
| Recognized calls | 529 → 562 | 559 → 597 |
| Matched declarations owning a call | 113 → 131 | 131 → 153 |
| Matched declarations without a call | 23 → 5 | 28 → 6 |
| Reports with a recognized log call | 63 → 71 | 63 → 71 |
| Matched frame methods | 488 → 488 | 1,032 → 1,032 |
| Edits reached from logs alone | 58 → 60 | 58 → 60 |
| Edits reached by values | 134 → 135 | 141 → 142 |
| Edits reached with receiver edges | 158 → 160 | 164 → 166 |
| Edits reached with unlimited receiver traversal | 177 → 179 | 179 → 181 |
| Reports reached with receiver edges | 87 → 89 | 90 → 92 |
| Reports reached with unlimited receiver traversal | 93 → 95 | 93 → 95 |

The [remaining ownership gaps](results/logger/unowned.csv) all have a nested declaration that owns recognized calls. In the all view these occur in PHOENIX-3826, PHOENIX-4242, PHOENIX-4960, PHOENIX-5506, TEPHRA-179 and TEPHRA-239. The prior view omits the TEPHRA-179 gap. This is a distinction between the source range containing a call and the method that owns it. Treating every enclosing range as an additional independent logging site would inflate coverage.

| Top 10 out of 178 | Prior | All | Gains / losses in each view | Rank changes in each view |
|---|---:|---:|---:|---:|
| Initialized | 44 → 44 | 44 → 44 | 0 / 0 | 0 |
| Distance | 46 → 46 | 46 → 46 | 0 / 0 | 5 |
| Stored | 43 → 43 | 44 → 44 | 0 / 0 | 0 |
| Supplied | 41 → 41 | 42 → 42 | 0 / 0 | 0 |

### Five distance rank changes

The same reports change by the same amounts in both views. For each candidate, add `0.32 / (3 + d)` to its initialized score for positive receiver distance d, otherwise add zero. Count candidates scoring above the best matching edit, then include all candidates scoring exactly the same, including the edit itself. The sum is the reported worst-tie rank. For reproduction use the frozen initialized scores in [methods.tsv.xz](results/twelfth/methods.tsv.xz), treating an empty score as zero, and the receiver distance in the corresponding R record.

| Report | Primary | Strictly above | Tied with edit | Rank |
|---|---|---:|---:|---:|
| MRELEASE-1022 | Yes | 62 → 52 | 1 → 1 | 63 → 53 |
| MRELEASE-1154 | No | 583 → 69 | 1,412 → 1 | 1,995 → 70 |
| CONTINUUM-1814 | No | 49 → 49 | 8 → 9 | 57 → 58 |
| MRELEASE-1037 | Yes | 205 → 206 | 1 → 1 | 206 → 207 |
| MRELEASE-697 | Yes | 54 → 56 | 1 → 1 | 55 → 57 |

The only two additional reports with recognized calls outside the primary group are CONTINUUM-1814 and MRELEASE-1154. In CONTINUUM-1814 one extra competitor ties the best edit. In MRELEASE-1154 the sole edited method was already the matched logging method. Its [line 564](https://github.com/apache/maven-release/blob/b95c97c6fc6a12cb0130e994a959ab2a0f3c280c/maven-release-manager/src/main/java/org/apache/maven/shared/release/phase/AbstractRewritePomsPhase.java#L564) contains a logInfo call. One operand edge reaches the concatenation in that same method. Its initialized score was zero and its distance score becomes 0.08. This is a within-method match and a large change in tie size. The only other newly reached edit is the cross-caller witness in MRELEASE-1022.

The stored rule gains a single eligible candidate in MRELEASE-1154, outside the edited method. The supplied rule gains none. Neither changes a report rank. The historical metrics count positive expression paths even inside matched methods. Keep that definition for the audit comparison. Neither new path establishes a validated off-site causal chain. With just ten affected reports, observing no Top 10 changes does not establish that the rule is ineffective in other projects.

## Reproduction on the cloud host

Start in research/graph-atlas with Git history for [the twelfth publication](https://github.com/moleus/cpg_rca/commit/ef80e8b069dc3eb2fe174182043e8e70e7f8baf4) and [the flag](https://github.com/moleus/cpg_rca/commit/1c8529f946eae9303c9d845ac8d17b7490972e24). Use the [frozen inputs](../twelfth-inputs.md#reproduction), Python 3.13.5, JDK 21.0.13, Perl, Git and gzip on Linux. W contains the twelfth mirrors, prospective-twelfth/roots, prior, eligibility.csv and root-counts.csv. Choose a separate writable scratch directory outside W and the checkout.

```sh
export PYTHONHASHSEED=0
python3 -B whole/logger_replay.py "$W" "$LOGGER" --primary
python3 -B whole/logger_replay.py "$W" "$LOGGER"
```

The optional first run writes LOGGER/primary. The full run writes LOGGER/full. The default uses three processes. For a split run use `--stage build` then `--stage score` in the same scratch directory. The script reuses a projection only after checking the compiler and input fingerprint and its compressed file hash. It uses no application build, annotation processors, runtime execution or added classpath. All parent trees, manifests and Java blobs are verified.

An isolated build of the 19 original class files with three Python sources reproduced the archived compiler fingerprint. The comparison uses the original twelfth Java production classifier, Python and Perl rankers, graph builder and prior. Only Whole.java, worker.py and their regression test come from the flag revision. Both arms enable extra traversals. The five tests include repeated calls, a similar name and a logInfo call outside the matched method.

Each flag-off projection must reproduce the original compressed projection hash and every shared audit field except the separately checked compiler version. The version in cases.csv identifies the experimental arm. Controls with no added calls must also reproduce the complete uncompressed stream after removing only the three new counters. For projections with added calls or remaining owner gaps the script uses a graph dump in memory to map log root IDs to their owning declarations and confirm every added root is a logInfo call. This recovers owner counts that the old worker did not emit. Both rankers must agree on every rank, including misses, for every projection.

A second scoring pass with the nested ownership checks reproduced cases.csv, targets.csv and summary.csv byte for byte. Filtering the full tables to the primary reports reproduced the rows of the 26-report checkpoint. An independent tally checked the target distances, audit differences and paired totals.

### Reading the tables

* Cases are keyed by issue, view and arm. `changed_fields` lists differences from the corresponding frozen audit, excluding version. The logMethods field counts matched input keys. logOwners and logWithoutCall count distinct active declarations. The logs field counts call sites.
* Targets are paired by issue, view and pre-fix method. Positive distances denote paths. A value of −1 denotes absence. For the four expression walks, path columns record edge types from the edit back to the observation. The local graph projection keeps the individual node locations. To inspect the receiver witness, start at the receiver node in the R record and follow predecessor IDs in P records for mode 1.
* The unowned table lists every flag-on log-role declaration without a recognized call. The nested columns use method IDs from the compiler dump and strict containment of the child's source range in the same file.
* Summary rows show totals before and after the change. Up and down count reports with an increase or decrease. For Top 10 these count hits gained and lost. The changed_ranks column includes movements outside the first ten. The reported controls are paired diagnostics on repeated projects and cannot establish equivalence.
