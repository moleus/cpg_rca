# Prospective full-source experiment

The [frozen intake, exclusions and endpoint](ninth-inputs.md) precede scoring. The [eligibility checkpoint](whole/NINTH.md) confirms the 32-report primary population. Keep the historical candidate pool separate from the enlarged comparison.

## What changes

The prior is frozen at the eighth implementation. Refit on exactly 387 historical reports and require identical initialized ranks for all 200 archived eighth inputs. Only the prior reuses the historical source selections. Blank the issue summary in the new handoff extraction. Runtime observations come from log lines, exception text and frame patterns in descriptions. Background features include pre-fix history and tests. The training, observation and label components are separate. As before, matching a patch is a proxy for localization.

All 215 direct parents enter both builds, even if a report lacks anchors, eligibility or a matching changed method. Every regular Java blob, including tests and checked-in generation, must hash back to the pinned tree. A completed graph needs its complete file set, parsed declaration count, expression nodes, edges and call-site accounting. The compiler receives source and roots only. No project build, processor, post-fix test or issue text is passed to the JVM. Git data and the Java workers run on the cloud host.

* **Prior roots, primary.** The original six log and ten frame candidates at most. Compare combined against initialized on the union of all declarations and unmatched historical candidates. The original 24-hop signals make this contrast comparable to the development experiment. No file, method or connectivity filter applies to the union.
* **All roots, sensitivity.** Use every template and frame match returned by the historic production-source matcher before truncation. Also test unique matches from the stem, method name and line of observed frames. Roots can be missing or ambiguous even if every file parsed. A method that appears on a stack is not always where the data was produced.
* **Both runs.** Compare shortest paths with and without a depth limit. The JVM checks every distance through 24 hops against unrestricted traversal. Record the hard receiver filter on the old pool as a negative control. It does not participate in the primary ranking. Preserve root counts, compiler diagnostics, method ID collisions, labels with no match, path coverage and every rank. Repeated issues within projects remain clustered.

A new method with no prior and no bonus remains in the bottom tie. A tied method gets the worst position. Zero means no identified target. Unknown eligibility blocks reporting the primary number. A missing build is counted as a miss, reported explicitly and makes the command fail. A source-only run with empty observations can audit graph construction while waiting for inputs. It cannot produce rankings. The primary cohort includes only strict off-stack reports with no cross-project duplicate. Also report all inputs, the stricter duplicate exclusion, outside-frame-file cases and individual projects. The required number of hits is the ceiling of four fifths of the relevant case count.

## Replay in the cloud

Start from the [eighth numerical cache](eighth-replay.md), including receivers-eighth.zip. W must also contain graph-atlas/old/scripts from the original archive and research/rca-evidence/apache with build.py and fetch.py from [the peer revision](https://github.com/moleus/cpg_rca/tree/61aee5224dc357846c9017a79742b81e2ff782aa/research/rca-evidence/apache). Set W and RUN to distinct absolute writable paths. Use a fresh W/prospective, fresh project feature directories, JDK 21, [pinned packages](requirements.txt) and the atlas directory as current directory. Existing Jira pages and bare mirrors belong in W/ninth. The fetch stage verifies each pinned field digest. No report or source text belongs in published scores.

```sh
export W RUN PYTHONHASHSEED=0 LOKY_MAX_CPU_COUNT=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
sh whole/build.sh &&
python3 -Bm atlas.ninth "$W" fetch &&
python3 -Bm atlas.ninth "$W" projects &&
python3 -Bm atlas.ninth "$W" prior &&
python3 -Bm atlas.ninth_graph "$W" prior &&
python3 -Bm atlas.ninth_graph "$W" all &&
python3 -Bm atlas.ninth_score "$W" prior &&
python3 -Bm atlas.ninth_score "$W" all
```

The projects and graph commands accept optional repository names for checkpointing. Use the source mode of atlas.ninth_graph if Jira is unavailable. It never substitutes for the other two modes. Graph cache reuse checks source pins, root digests, compiler class files, runner version and compressed projection hashes. The eligibility table and the two audits and summaries go under W/prospective. Retain the prior score files separately from target files. Keep the projections until their identities and aggregate scores are independently verified. Disposable compiler files go under RUN. Never delete or overwrite another experiment's inputs.

## Independent stage checks

The [ledger verifier](atlas/ninth_gate.pl) joins the frozen intake, Git manifests, overlap records and independent [frame counts](whole/VERSIONS.md). It checks eligibility, re-counts paired outcomes for all published groups, reconciles calls with the unvisited count and requires the same compiler graph under both root policies. It rejects missing reports, changed baseline ranks, paths to unrepresented targets and incompatible summaries. Its output uses counts. The eligible target count in the prior pool is retrieved. The mapped count includes unambiguous declarations and unmatched prior targets. The two optimistic bounds retain existing hits and promote every reachable target, as in the [historical check](project-limits.md).

The [paired results](ninth-results.md) include [the additional control](project-calibration.md). Run the following from this directory. Omit all three trailing names for an eligibility-only check.

```sh
perl atlas/ninth_gate.pl whole/results/ninth prior all calibration > "$W/ninth-gate.csv" &&
diff -u results/ninth-gate.csv "$W/ninth-gate.csv"
```

## What the pre-existing ranker missed

The [32 patch reviews](ninth-reviews.csv) were written after inspecting the original ranks. These are hypotheses from the fixes, including an explicit uncertain case. They are excluded from model inputs. The [group audit](results/ninth-reviews.csv) checks that exactly one review covers each primary report. It also reports the overlapping subsets with a single label, any original retrieval and complete original retrieval.

The earlier pool has 39,223 candidates across 32 reports, including 156 of 212 labels. At least one label appears in 31 reports and all labels appear in 24. JSPWIKI-932 is the sole retrieval miss. Its fix changes iteration over a mutable collection to iteration over a snapshot. Of 13 single-label reports, three are prior Top-10 hits. Five primary reports have a stale but unique frame location under the [version comparison](project-limits.md). All five are prior misses. These small groups cannot establish causation.

In each of the two largest mechanism groups every case has at least one original candidate. One of seven conversion or schema cases makes the first ten. Two of seven validation or configuration cases do. The fixes include failing to escape braces, treating a missing column property as present and retaining properties from an earlier context. A path through any string or configuration object can connect many methods without distinguishing the relevant property, representation or lifetime.

```sh
perl atlas/ninth_gate.pl --reviews whole/results/ninth prior all calibration > "$W/ninth-reviews.csv" &&
diff -u results/ninth-reviews.csv "$W/ninth-reviews.csv"
```
