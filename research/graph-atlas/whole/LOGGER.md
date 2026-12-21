# Does recognizing logInfo improve method localization?

[Replay](logger_replay.py) · [Paired cases](results/logger/cases.csv) · [Edited methods and paths](results/logger/targets.csv) · [Summary](results/logger/summary.csv) · [Original twelfth experiment](TWELFTH.md)

**Recognizing logInfo restores a log call in seven previously silent primary reports. No primary Top 10 decision changes.** The 26 reports were fixed before this diagnostic. The same code and evidence were examined in the twelfth study, so these results cannot be used as an independent evaluation.

## Paired design

This checkpoint covers all 26 primary reports and their 61 edited methods. Each report contributes two source projections, each run with the flag off and on. Both projections use the entire pre-fix Java tree, including tests and examples. The earlier selection of files used to fit the initialized prior stays frozen.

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

All 26 reports retain the same 139,216 candidate occurrences per view. The flag adds calls in eight reports. CONTINUUM-1217, CONTINUUM-1219 and CONTINUUM-1513 each gain one. MRELEASE-364, MRELEASE-618 and MRELEASE-697 gain four, two and four. MRELEASE-1037 already has one call and gains a second. MRELEASE-1022 gains ten in prior and fifteen in all. The other 18 primary reports are unchanged controls in both views.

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

## Reproduction on the cloud host

Start in research/graph-atlas with Git history for [the twelfth publication](https://github.com/moleus/cpg_rca/commit/ef80e8b069dc3eb2fe174182043e8e70e7f8baf4) and [the flag](https://github.com/moleus/cpg_rca/commit/1c8529f946eae9303c9d845ac8d17b7490972e24). Use the [frozen inputs](../twelfth-inputs.md#reproduction), Python 3.13.5, JDK 21.0.13, Perl, Git and gzip on Linux. W contains the twelfth mirrors, prospective-twelfth/roots, prior, eligibility.csv and root-counts.csv. Choose a separate writable scratch directory outside W and the checkout.

```sh
export PYTHONHASHSEED=0
python3 -B whole/logger_replay.py "$W" "$LOGGER" --primary
python3 -B whole/logger_replay.py "$W" "$LOGGER"
```

The optional first run writes LOGGER/primary. The full run writes LOGGER/full. The default uses three processes. For a split run use `--stage build` then `--stage score` in the same scratch directory. The script reuses a projection only after checking the compiler and input fingerprint and its compressed file hash. It uses no application build, annotation processors, runtime execution or added classpath. All parent trees, manifests and Java blobs are verified.

The original 19 class files and three Python sources must reproduce the archived compiler fingerprint. The comparison uses the original twelfth Java production classifier, Python and Perl rankers, graph builder and prior. Only Whole.java, worker.py and their regression test come from the flag revision. Both arms enable extra traversals. The five tests include repeated calls, a similar name and a logInfo call outside the matched method.

Each flag-off projection must reproduce the original compressed projection hash and every shared audit field except the separately checked compiler version. The version in cases.csv identifies the experimental arm. Controls with no added calls must also reproduce the complete uncompressed stream after removing only the three new counters. For affected projections the script uses a graph dump in memory to map log root IDs to their owning declarations and confirm every added root is a logInfo call. This recovers owner counts that the old worker did not emit. Both rankers must agree on every rank, including misses, for every projection.

### Reading the tables

* Cases are keyed by issue, view and arm. `changed_fields` lists differences from the corresponding frozen audit, excluding version. The logMethods field counts matched input keys. logOwners and logWithoutCall count distinct active declarations. The logs field counts call sites.
* Targets are paired by issue, view and pre-fix method. Positive distances denote paths. A value of −1 denotes absence. For the four expression walks, path columns record edge types from the edit back to the observation. The stored graph keeps the individual node locations. To inspect the receiver witness, start at the receiver node in the R record and follow predecessor IDs in P records for mode 1.
* Summary rows show totals before and after the change. Up and down count reports with an increase or decrease. For Top 10 these count hits gained and lost. The changed_ranks column includes movements outside the first ten. The reported controls are paired diagnostics on repeated projects and cannot establish equivalence.
