# Seventeenth transfer test on complete Java trees

**Four hits in ten difficult reports. Eight were required.** Initialization, fusion, the previous registered score, the three individual diagnostics and their production union found exactly the same four reports in the Top 10. The new rules promoted no methods. The evidence supports neither an improvement from these rules nor the 80% target. The test covers three projects and ten reports. It is too small to estimate transfer to other projects precisely.

[Pre-registration](../seventeenth-inputs.md) · [Data quality](SEVENTEENTH-QUALITY.md) · [Prediction hashes](results/seventeenth/predictions.csv) · [Registered results](results/seventeenth/evaluation/summary.csv) · [All stages](../results/seventeenth-stages.csv)

| Set | Reports | Required | Initial | Fusion | Registered 16 | Field | Dispatch | Clause | Union |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Primary | 10 | 8 | 4 | 4 | 4 | 4 | 4 | 4 | 4 |
| No recorded repeats | 10 | 8 | 4 | 4 | 4 | 4 | 4 | 4 | 4 |
| Outside recognized frame files | 9 | 8 | 3 | 3 | 3 | 3 | 3 | 3 | 3 |

The primary set requires clean, strict, remote reports with no edited method in recognized frames. The last row also excludes EAGLE-491 because an edited file appears in a frame. The first two sets coincide. The rows overlap and must not be added.

**The definition of a fix matters.** A later [label sensitivity check](SEVENTEENTH-QUALITY.md#replaying-the-seven-sealed-rankings-with-reviewed-labels) holds the sealed rankings fixed and excludes incidental edits. Three hits remain after dropping unrelated changes and formatting. One remains under the reviewer's narrowest definition of a relevant behavior change. The original 4/10 remains the registered result.

## Where rankings changed

The [cases](results/seventeenth/evaluation/cases.csv) use the worst position of the highest scoring uniquely mapped edit. No tie crossed the ten-place boundary in any of the 70 vectors. [Tie blocks](results/seventeenth/evaluation/ranks.csv) also record the number of methods strictly ahead. V and R count edits reached by a positive value path and by a path allowing receiver edges. In these ten cases a call path reached all 24 edits.

| Report | Candidates | Edits | V | R | Initial | Fusion | Registered 16 and union |
|---|---:|---:|---:|---:|---:|---:|---:|
| CARBONDATA-2016 | 9,120 | 2 | 0 | 2 | 860 | 610 | 611 |
| CARBONDATA-2646 | 10,528 | 1 | 1 | 1 | 1 | 1 | 1 |
| CARBONDATA-3371 | 11,693 | 8 | 4 | 6 | 57 | 18 | 18 |
| CARBONDATA-94 | 6,115 | 2 | 2 | 2 | 3 | 3 | 3 |
| EAGLE-471 | 8,244 | 2 | 0 | 0 | 39 | 45 | 45 |
| EAGLE-491 | 8,256 | 2 | 0 | 1 | 5 | 5 | 5 |
| EAGLE-851 | 10,261 | 2 | 1 | 1 | 432 | 70 | 70 |
| SLIDER-1236 | 8,333 | 1 | 1 | 1 | 8,333 | 1,793 | 1,793 |
| SLIDER-399 | 4,406 | 1 | 0 | 0 | 1 | 1 | 1 |
| SLIDER-905 | 7,194 | 3 | 2 | 2 | 40 | 12 | 12 |

Five misses moved up from initialization to union, one moved down. The earlier recovered tier moved CARBONDATA-2016 down one relative to fusion. SLIDER-1236 was absent from initial retrieval. Its expanded initial score tied with 7,582 other methods. SLIDER-399 ranked first without a positive receiver path. Mandatory reachability would remove this hit.

The [descriptive comparison](results/seventeenth/comparisons.csv) was added after evaluation. Both initial and final rankings have two first places and three Top 3 hits. Moving SLIDER-905 and CARBONDATA-3371 inside the first 30 raised MRR@30 from 0.2533 to 0.2672. Ranks beyond 30 contribute zero. A uniform random permutation would yield an expected 0.0277 Top 10 hits across all ten reports, about 0.28% per report. For a pool of N with M mapped edits, the chance of any hit is one minus C(N−M,10) / C(N,10). This calculation allows multiple correct methods and a different pool size per report. The initial model already uses program features. Neither random ordering nor this transfer comparison isolates the value of a graph over a log-template search.

## Acquisition, chronology and visibility

The [protocol](https://github.com/moleus/cpg_rca/commit/1bdb95b31b89844d17a63740e25e7a29e44e5aff) precedes collection. The [eleven-project ledger](../results/seventeenth-link.csv) retains even EventMesh and Metron with zero records. Fourteen Jira pages yielded 3,325 fixed reports, 222 with accepted log evidence, 115 with one compatible chronological link and 81 with edits to existing production Java files. Seven projects had no such pair. The sample is conditional on reporting and matching. It is not representative of the incident mix in a running service.

* The cloud repeat matched the page field fingerprints, pinned revisions and six collection tables byte for byte. It used the already published seventh [overlap table](../results/seventeenth-overlap.csv) and checked the pin and archive tests. The 4,846-pair history extension was checked on the collecting host and was not downloaded again. The sparse checkout initially lacked three archive paths. Supplying the tracked objects from the local checkout in a temporary directory fixed the test fixture and all 42 input checks passed. The one earlier normalized overlap leaves 80 clean. Five more within-project repeats leave 75 before applying the difficulty mask.
* [Source verification](https://github.com/moleus/cpg_rca/commit/c792d4a6d58b86aee802265a79a77fdd1ffa57bc) checked every regular Java blob, path and manifest. There were 74,413 path occurrences in 81 distinct parents, including tests and examples, with 413,314,679 bytes counted at each occurrence. The [batch inventory](results/seventeenth/blobs.csv) counts 14,043 distinct parent blobs summed across repositories and 14,122 including the modified after-images used for label reconstruction. The [per-parent content hashes](results/seventeenth/source-content.csv) cover pre-fix inputs only. No project build, execution or file limit was used.
* [Frozen eligibility](https://github.com/moleus/cpg_rca/commit/daba6e638ef2c00aa5a441b3faf757b665199a19) precedes the new prediction. The inherited prior used 387 historical training reports and checked 200 old controls. The label mapper, eligibility filters and original initialization audit had seen edit locations and original ranks. This is a prospective rule test with an already visible baseline. Seven reports without edit keys stayed in the intake. The three rule-development cases and the earlier 240 historical cases contribute no new tests here.
* The [scoring adapter](https://github.com/moleus/cpg_rca/commit/ad17cc2663d2216fa66e00cb358e353ef903ca73) used all methods. It keeps issue identifiers for routing only. The permitted evidence consists of recognized logs, exception headers, frames and recovered diagnostic text. There are no issue names, free narrative, edit labels or patches in the rule inputs. A second scoring pass checked the exact receipts with file and process checks during the prediction loop. This audit applies to that loop, not module initialization or the earlier generation of features. The [thirteen locked files](../results/seventeenth-lock.sha256) and Whole were unchanged.
* [The prediction checkpoint](https://github.com/moleus/cpg_rca/commit/1a997ae93b5ef282374dd4ff6af7bd542da79bd8) was verified against the remote branch before stage comparisons and assessment. It records 70 vectors, candidate order, the boundary at rank ten, sparse signal and compiler marks and the unlabelled feature archive. In particular there was no target stream in this checkpoint. The guarded replay checked 28 registered inputs and two compiler invocations.

## What reached the rules?

[Evidence](results/seventeenth/channels.csv) · [Compiler checks](results/seventeenth/compiler.csv) · [Signals](results/seventeenth/recovered.csv) · [Marks](results/seventeenth/marks.csv)

The previous error tier recognized one cast pattern in CARBONDATA-2016 and marked two methods. No additional recovered line survived in the ten reports. The new rules ran the compiler on two complete projects at their respective pre-fix revisions. The repeated inventory and method order matched all 17,376 methods in 2,287 Java files. There were no syntax errors in these two passes but 21,784 attribution diagnostics. Missing classpath information can prevent a match.

* In CARBONDATA-2016 the dispatch screen fired. The compiler counted 67 prefixes and zero matching throw sites. The required unique throw was absent.
* In EAGLE-491 the missing-assignment screen fired. The compiler counted five dereferences, two field reads and two initialized cases. Neither satisfied the missing-assignment conditions.
* No clause screen fired. The other eight reports kept their previous order without a compiler trigger. No production method obtained a new tier. The union and all three single-rule rankings preserve the complete registered ordering. A null result here measures the coverage of the rule conditions. It cannot measure ranking quality conditional on promotion.

## Candidate and graph coverage

[Source and graph inventory](results/seventeenth/graphs.csv) · [Coverage counters](results/seventeenth/coverage.csv) · [Gates](results/seventeenth/seventeenth-gate.csv) · [Variable declarations](results/seventeenth/variable-census/cases.csv) · [Path records](results/seventeenth/variable-census/paths.csv)

Both full views finished for every parent. The prior view takes the first six matched logging methods and ten matched stack methods. The all view restores eight logger and 80 stack methods. It also retains 857 source positions for separate diagnostics. All 81 graph pairs agree on declaration order, nodes, edges and source inventory. The numbers below count occurrences in one view. Adjacent revisions can contain the same declarations many times.

| Quantity | Count |
|---|---:|
| Parsed Java files | 74,413 |
| Declarations / bound method identities | 685,784 / 683,719 |
| Nodes / edges | 13,701,028 / 18,771,513 |
| Source invocation sites | 3,014,712 |
| Source / other / uncertain / unvisited sites | 1,449,293 / 952,621 / 612,798 / 0 |
| Recovered calls / constructions in initializers | 2,136 / 561 |
| Variable declarations / unbound | 1,768,422 / 5,942 |
| Bound / unbound variable accesses | 4,938,299 / 120,451 |
| Syntax / attribution diagnostics | 1,308 / 924,926 |

All 2,697 recovered invocations and constructions remained uncertain. Of the 5,942 unbound variable declarations, 1,888 are locals, 3,353 parameters and 701 fields. No ambiguous or missing variable mapping remained among bound declarations. The graph records 592 extra parameters separately. Syntax diagnostics affected 38 snapshots and attribution diagnostics all 81. The class path excluded the applications' dependencies. Visiting every file and every site does not guarantee a resolved edge.

The original retrieval had 100,156 candidates and included 149 of 260 edits in 40 reports. Full enumeration added 585,628 methods. No prior key was unmatched and no declaration was excluded by a file cap. Each of the 260 edit keys maps to exactly one declaration with an expression. In the primary group retrieval covered 18 of 24 edits, full enumeration all 24. Across both views and two path modes there are 1,040 records, including failed searches.

| Outcome | Limited starts, edits / reports | All starts, edits / reports |
|---|---:|---:|
| Value path | 147 / 55 | 153 / 55 |
| Including receivers | 171 / 58 | 176 / 58 |
| Including receivers without depth limit | 188 / 58 | 193 / 58 |
| Positive call distance | 164 / 37 | 161 / 35 |
| Retained by historical hard filter | 95 / 26 | 97 / 26 |

Additional matches changed the numbers of edits reached, without gaining a report on value or receiver paths. Positive distance excludes starting methods. A simple strategy preserving initial hits and only promoting edits with positive receiver distance could cover at most 64 of 81 reports here, one short of the target even with perfect selection. On the difficult set its analogous optimistic ceiling is nine of ten. Neither limit applies to a ranking using different evidence.

The [historical diagnostics](results/seventeenth/all-summary.csv) had 16 initial hits, 17 with a distance bonus, 14 with the supplied bonus and ten under the hard filter. That filter excluded every correct answer in six original hits. One further hit fell below the cutoff and one miss became a hit. For the primary set it retained an edit in seven reports and had three hits. No hard filter was used in the registered comparison. These diagnostics are label-aware and separate from the seven scores.

## Reconciliation after assessment

The [assessment](https://github.com/moleus/cpg_rca/commit/535a17fb9ee7c8c29ce83a552ea232ac9f236920) used the published prediction commit as an ancestor. The feature-only method and graph outputs matched the later extraction with targets byte for byte. Two replays each reproduced 1,134 stage ranks over 81 reports. The predictor then reproduced the sealed receipts before joining labels. The [independent implementation](seventeenth_verify.py) checked all candidate orders, initialized scores and ranks. With the local feature cache it independently reconstructed fusion and tiers over 84,150 primary candidates using the archived numerical features and compiler flags. This independently checks the score computation, not the shared compiler, source parser or correctness of the edits as causal labels.

The cloud worker kept filtered repositories and the larger working directories in temporary shared memory. Local compressed backups of the four contributing mirrors and scoring inputs passed archive comparison. Each of the 162 graph streams was compressed and checked by reproducing the original bytes. The local Jira pages, source blobs and per-report intermediate features remain outside Git. There were about 91 MiB free on the persistent volume after publishing the assessment and 89 MiB after the paired checks. Shared memory had about 7.6 GiB free at evaluation. The additional excerpt streams are temporary and can be recomputed from the checked mirrors. The seven non-contributing mirrors are temporary. Recreate caches from the pinned inputs if the cloud worker is unavailable. The [quality report](SEVENTEENTH-QUALITY.md) covers changed spans and additional evidence cuts.

## Reproduction

### Published tables

Use a complete checkout of `research/graph-atlas`. Use the same Python environment as [intake sixteen](SIXTEENTH.md#how-to-reproduce). The overlap tests additionally require the three archived ZIPs tracked in this checkout. Setting ARCHIVE_INPUTS to a directory with the two peer projections also rechecks the full pin screen. The offline numerical verifier checks every initialization vector and the tables. Supplying the local body cache below also reconstructs fusion, registration and all four diagnostic variants.

```sh
set -eu
export PYTHONPATH="$PWD:$PWD/whole:${PYTHONPATH:-}" ATLAS_INTAKE=seventeenth
sha256sum -c results/seventeenth-lock.sha256
prove atlas/seventeenth_inputs.t
T=whole/results/seventeenth
python3 -Bm atlas.seventeenth_check sources
python3 -Bm unittest atlas.test_seventeenth
perl atlas/ninth_gate.pl --seventeenth "$T" | cmp - "$T/intake-gate.csv"
perl atlas/ninth_gate.pl --seventeenth "$T" prior all | cmp - "$T/seventeenth-gate.csv"
perl atlas/recent_stages.pl seventeenth | cmp - results/seventeenth-stages.csv
(cd whole && python3 -Bm unittest test_seventeenth && python3 -B ninth_replay.py --seventeenth)
python3 -B whole/seventeenth_totals.py
python3 -B whole/seventeenth_verify.py
python3 -B whole/seventeenth_comparisons.py
```

### From source

Use a fresh scratch copy of the atlas directory with the published earlier results, the [historical environment](FIFTEENTH.md#reproduction-on-a-fresh-output-directory), OpenJDK 21.0.13 and the prior's original 387 training and 200 control records. W points to the working tree for the readers and the historical feature directories. RUN and BODY_CACHE point to scratch output and feature cache directories. The cloud replay used a private shared-memory W with the original historical assets linked from the ninth work directory. Check all seven [input tables](../seventeenth-inputs.md#replay-the-selection) and the frozen registration. Retain the checked page snapshots and filtered trees. Disable lazy fetching. Only the explicit blob batches fetch the Java objects needed to reconstruct the linked revisions.

```sh
set -eu
export W RUN BODY_CACHE ATLAS_INTAKE=seventeenth PYTHONHASHSEED=0
export PYTHONPATH="$PWD:$PWD/whole:${PYTHONPATH:-}"
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 LOKY_MAX_CPU_COUNT=1
export GIT_NO_LAZY_FETCH=1 GIT_NO_REPLACE_OBJECTS=1
export WHOLE_CLASSES="$RUN/classes" DIAGNOSTIC_CLASSES="$RUN/diagnostic-classes"
D="$W/prospective-seventeenth"
T=whole/results/seventeenth
mkdir -p "$D" "$RUN" "$BODY_CACHE" "$DIAGNOSTIC_CLASSES"
sha256sum -c results/seventeenth-lock.sha256
# Count reachable commits and trees from each fixed revision in the filtered mirrors.
python3 -B - "$W/seventeenth" "$T/histories.csv" <<'PYTHON'
import csv, json, pathlib, subprocess, sys
from collections import Counter
pins = json.load(open("seventeenth.json"))
rows = list(csv.DictReader(open(sys.argv[2])))
assert len(rows) == len(pins) == len({x["prefix"] for x in rows}) == 11
for row in rows:
    repo, rev = pins[row["prefix"]]
    assert (repo, rev) == (row["repo"], row["head"])
    git = ["git", "-C", pathlib.Path(sys.argv[1]) / (repo + ".git")]
    assert subprocess.check_output(git + ["rev-parse", "--is-shallow-repository"]) == b"false\n"
    ids = subprocess.check_output(git + ["rev-list", "--objects", "--no-object-names", "--filter=blob:none", rev])
    counts = Counter(subprocess.check_output(git + ["cat-file", "--batch-check=%(objecttype)"], input=ids).splitlines())
    assert counts == {b"tree": int(row["trees"]), b"commit": int(row["commits"])}
PYTHON
python3 -Bm atlas.fifteenth_blobs "$W" >"$RUN/blobs.csv"
cmp "$T/blobs.csv" "$RUN/blobs.csv"
python3 -Bm atlas.seventeenth_sources "$W" "$RUN/content.csv"
cmp "$T/source-content.csv" "$RUN/content.csv"
python3 -Bm atlas.variable_census "$W" build
for repo in commons-compress carbondata eagle incubator-retired-slider
do
  JAVA_TOOL_OPTIONS="-XX:ActiveProcessorCount=2" python3 -Bm atlas.ninth "$W" projects "$repo"
done
python3 -Bm atlas.ninth "$W" prior
python3 -Bm atlas.seventeenth_check "$W" eligibility
for f in eligibility root-counts
do
  cmp "$D/$f.csv" "$T/$f.csv"
done
perl atlas/ninth_gate.pl --seventeenth "$D" | cmp - "$T/intake-gate.csv"
```

Freeze eligibility before the main projections. The features-only extraction writes the methods and graphs in the scratch copy. It does not open the target stream. The prediction script creates a fresh receipt or compares it to an existing one. The second guarded pass reruns scoring and checks the exact receipts. A clean replay should leave the published checkout untouched.

```sh
javac -proc:none -cp "$WHOLE_CLASSES" -d "$DIAGNOSTIC_CLASSES" whole/DiagnosticRules.java
python3 -Bm unittest atlas.test_diagnostic_rules
python3 -Bm atlas.seventeenth_predict "$W" prepare
for view in prior all
do
  python3 -Bm atlas.ninth_graph "$W" "$view"
done
python3 -Bm atlas.seventeenth_check "$W" graphs
(cd whole && python3 -B ninth_replay.py --seventeenth --extract "$W" --features-only)
python3 -Bm atlas.body_project "$W"
cmp "$BODY_CACHE/seventeenth/source.csv" whole/results/body/seventeenth/source.csv
sha256sum -c results/seventeenth-lock.sha256
python3 -Bm atlas.seventeenth_predict "$W" seal
python3 -Bm atlas.seventeenth_guard "$W"
```

### Only after verifying the published prediction commit

Use the commit linked above as SEAL. Compare the entire stage outputs, recompute the method archive with labels present and require byte equality with the feature-only export. The compressed target stream includes a timestamp, so compare its decompressed bytes. The last three commands examine the already assessed data.

```sh
SEAL=1a997ae93b5ef282374dd4ff6af7bd542da79bd8
for view in prior all
do
  python3 -Bm atlas.ninth_score "$W" "$view"
  for kind in audit summary
  do
    cmp "$D/$view-$kind.csv" "$T/$view-$kind.csv"
  done
done
python3 -Bm atlas.variable_census "$W" audit
for name in cases controls loop-controls loops paths
do
  cmp "$D/variable-census/$name.csv" "$T/variable-census/$name.csv"
done
mkdir -p "$RUN/confirm"
cp "$T"/eligibility.csv "$T"/*-audit.csv "$T"/*-summary.csv "$RUN/confirm/"
(cd whole && python3 -B ninth_replay.py --seventeenth --extract "$W" --folder "$RUN/confirm")
cmp "$T/methods.tsv.xz" "$RUN/confirm/methods.tsv.xz"
cmp "$T/graphs.csv" "$RUN/confirm/graphs.csv"
gzip -dc "$T/targets.tsv.gz" >"$RUN/targets.tsv"
gzip -dc "$RUN/confirm/targets.tsv.gz" | cmp - "$RUN/targets.tsv"
python3 -Bm atlas.seventeenth_evaluate "$W" "$SEAL" "$RUN/evaluation"
diff -r "$T/evaluation" "$RUN/evaluation"
python3 -B whole/seventeenth_verify.py "$BODY_CACHE"
python3 -Bm atlas.fifteenth_quality "$W"
python3 -B whole/seventeenth_followup.py "$W" "$RUN/followup"
diff -r "$T/followup" "$RUN/followup"
```
