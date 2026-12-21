# Can the locked ranking transfer to new Apache projects?

**The registered fusion found an edited method in the Top 10 on 1 of 8 reports (12.5%). The threshold was 7 of 8.** The initialized ranking also found one, on a different report. Fusion gained OODT-7 and lost CELEBORN-2248. No target was first. The paired net change was zero and the exact two-sided project sign-flip p was 1. Four projects and two changed decisions offer little precision. This test misses its target and cannot establish equivalent accuracy.

[Data check](https://github.com/moleus/cpg_rca/commit/ad9962f2e0d8bbcb2c7918f1ca13796bfd64e6f9) · [Frozen cohort](https://github.com/moleus/cpg_rca/commit/d297b672695e94dcd19a1d6553ec0266aac06839) · [Paired replay](https://github.com/moleus/cpg_rca/commit/ca38c2b3ec98a6a3c49042d7ae065b73962fac28) · [Predictions before evaluation](https://github.com/moleus/cpg_rca/commit/ac29232c211024f953995b74067eb5ab991c0807) · [Evaluation](https://github.com/moleus/cpg_rca/commit/0498539db13358678aa703dd00aae34ebc261efa) · [Evidence quality](#what-can-be-lost-before-ranking)

## Which reports changed?

[All ranks](results/transfer/cases.csv) · [Paired changes](results/transfer/paired.csv) · [Top methods by ID](results/transfer/top.tsv) · [Reach and bounds](results/transfer/bounds.csv)

| Report | Candidates | Edits | Initial rank | Fusion rank | Reachable edits within 24 receiver steps |
|---|---:|---:|---:|---:|---:|
| CELEBORN-1424 | 3,638 | 1 | 169 | 80 | 1 |
| CELEBORN-2248 | 5,538 | 3 | **6** | 34 | 0 |
| HOP-4059 | 41,981 | 9 | 67 | 43 | 7 |
| HOP-4189 | 41,877 | 1 | 47 | 33 | 1 |
| HOP-4489 | 43,427 | 1 | 115 | 48 | 1 |
| OODT-427 | 9,666 | 2 | 335 | 338 | 0 |
| OODT-7 | 6,286 | 1 | 61 | **7** | 1 |
| PLC4X-163 | 6,157 | 2 | 6,157 | 1,937 | 0 |

**The new hit needs a qualification.** In [OODT-7](https://github.com/apache/oodt/commit/e574ac08cba9d976ea1bffdf51d9b1e683e5750b) the developer trimmed whitespace in `binPath` before escaping spaces, on [line 79 of the pre-fix method](https://github.com/apache/oodt/blob/496915f43ce717c218ecccbe904bae8c07d52964/metadata/src/main/java/org/apache/oodt/cas/metadata/extractors/ExternConfigReader.java#L53-L84). The retained 15-step witness starts on line 61 of the same method. It carries `workingDirPath` through a field and getter to the [command and working-directory log](https://github.com/apache/oodt/blob/496915f43ce717c218ecccbe904bae8c07d52964/metadata/src/main/java/org/apache/oodt/cas/metadata/extractors/ExternMetExtractor.java#L96-L104). This is a successful method lookup. The witness alone does not explain the changed value. The report has one accepted log, no recognized frame and no matching logger left after a 128-character cut.

In [CELEBORN-2248](https://github.com/apache/celeborn/commit/deb7538f23c739292030748abd99001f4aede225), all three edited methods in `SparkUtils.java` were already in the prior pool. One matched logger and five stack methods did not yield a qualifying receiver path to any of them even without the depth limit. The only initial hit left the Top 10. Conversely, [PLC4X-163](https://github.com/apache/plc4x/commit/94bba6cf8d787d62eacc29907cbdad1e896c5e29) has 15 recognized messages and 117 frame occurrences, but only one matched stack method and neither edit in the prior pool. More text does not ensure a usable path.

### Does the path start on the line that changed?

This follow-up was added **after evaluation**. The [line check](fifteenth_lines.py) reads the old-side line ranges of the zero-context Git diff for each keyed method. It tests the first point of the retained witness. Pure additions have no removed line. A separate flag identifies a point immediately before or after an insertion attached to the span or just before it. Every view and mode includes all 403 edit keys. [Locations](results/fifteenth-lines/locations.csv) · [Counts](results/fifteenth-lines/summary.csv)

| All-root view | Reached edits | With old-side change | Start on changed line | Reports containing such a start |
|---|---:|---:|---:|---:|
| Intake, receiver | 176 | 161 | 62 | 19 / 91 |
| Intake, values | 139 | 130 | 43 | 17 / 91 |
| Primary, receiver | 11 | 9 | 0 | 0 / 8 |
| Primary, values | 10 | 8 | 0 | 0 / 8 |

No primary start was adjacent to an insertion under the separate rule either. The check does not enumerate alternative paths. A multiline expression can start on another line. A match can involve unrelated expressions sharing a line. The selected primary reports exclude simple cases and are too few to estimate the general frequency of such mismatches.

## Denominators and bounds

The [eligibility ledger](results/fifteenth/eligibility.csv) contains all 91 reports. Twelve have no eligible method key. Thirty-six have unresolved logger scope, 15 edit a logger method, seven edit the same file, four are adjacent and 17 are remote under the earlier rule. Nine remote reports directly name an edited method in the stack. The eight remaining reports form the primary cohort. Neither HOP-4028 nor HOP-4224 belongs to it because both have logger edits. The unique cohort is consequently unchanged.

[Official groups](results/transfer/groups.csv) · [Independent groups and ceilings](results/transfer/summary-check.csv)

| Group | Reports | Required | Initial hits | Fusion hits | Gains | Losses |
|---|---:|---:|---:|---:|---:|---:|
| Primary | 8 | 7 | 1 | 1 | 1 | 1 |
| Unique | 8 | 7 | 1 | 1 | 1 | 1 |
| Outside frame filenames | 6 | 5 | 1 | 1 | 1 | 1 |
| Single edit | 4 | 4 | 0 | 1 | 1 | 0 |
| Multiple edits | 4 | 4 | 1 | 0 | 0 | 1 |
| Celeborn | 2 | 2 | 1 | 0 | 0 | 1 |
| Hop | 3 | 3 | 0 | 0 | 0 | 0 |
| OODT | 2 | 2 | 0 | 1 | 1 | 0 |
| PLC4X | 1 | 1 | 0 | 0 | 0 | 0 |

The outside-file sensitivity excludes reports sharing an edited filename stem with a recognized frame. Cohorts overlap. Only the primary threshold determines the result.

* **Mapping bound.** All 20 primary edit keys map uniquely. Thus the observed lower count is 1 and even crediting all possible misses with an unmapped key gives an upper count of 1. An ideal ordering with these keys could in principle hit all eight. Annotation quality and whether a patch identifies the cause are separate uncertainties.
* **Path bound.** Five primary reports have a receiver path to at least one edit with or without the depth limit. Giving an oracle every one of those wins and retaining the initial hit can cover at most 6 of 8. OODT-427 and PLC4X-163 are outside both sets. This ceiling applies only to positive bonuses restricted to those reachable methods on top of the fixed initialization. Fusion can reorder candidates outside the paths and has no such ceiling.
* **All 91.** Retain all reports in both diagnostic passes. The old ranking, expanded initialization and distance rule each found 24. With all roots the supplier rule found 22. Of the 79 reports with mapped targets, 51 have a receiver path to an edit, with or without the depth cap. Across all 91 the union of an initial hit and a receiver path covers 61, below the 73 needed for four fifths. The transfer model was scored only on its registered eight. There is no measured fusion accuracy on all 91.

## Other fixed arms

The table shows all pre-existing alternatives even when they lose the only initial hit. The three reciprocal rank components and the selected arm are fixed in the protocol. No arm was selected here.

| Arm | Top 1 | Top 3 | Top 10 | Gains / losses vs initial | MRR@30 |
|---|---:|---:|---:|---:|---:|
| supplied | 0 | 0 | 1 | 1 / 1 | 0.02500 |
| initialized | 0 | 0 | 1 | 0 / 0 | 0.02083 |
| flow | 0 | 1 | 1 | 1 / 1 | 0.08920 |
| mass | 0 | 1 | 1 | 1 / 1 | 0.06882 |
| boundary | 0 | 0 | 1 | 1 / 1 | 0.03920 |
| body_mass | 0 | 0 | 0 | 0 / 1 | 0.00463 |
| body_boundary | 0 | 0 | 0 | 0 / 1 | 0.00417 |
| **fusion (registered)** | 0 | 0 | 1 | 1 / 1 | 0.01786 |

MRR@30 gives zero credit beyond position 30. The fixed comparison was selected by Top 10 on 79 earlier development cases, where fusion had 25 hits. Models containing path, prior or source text features are not a pure comparison of a graph with a text-only search.

## Registration and data

The [policy commit](https://github.com/moleus/cpg_rca/commit/9934f09180c5434f3bc42ba65bd9cf66a5957796) precedes this intake. The [79-report development comparison](TRANSFER.md) selected fusion by Top 10 count with the specified tie order. The final transfer coefficients used 232 historical reports. Both coefficient digests, the development ledger and the policy were checked against GitHub before reading new targets. No transfer model was refitted or selected on this collection.

The [intake protocol](../fifteenth-inputs.md) fixes the projects, query, revision links and outcome. The 23 Jira pages in 20 projects include 5,801 fixed bugs, 310 reports with recognized logs and 183 chronologically compatible unique links. Ninety-one fixes in 16 projects modify existing production Java files. Taverna contributes zero. There are 91 distinct parents. This is a convenience sample of public reports, with no census of original application events. We score agreement with edits, which can include a workaround or changes to diagnostics.

* The [history receipt](results/fifteenth/histories.csv) counts reachable commits and trees from each pinned non-shallow history. Git object traversal used `git rev-list --objects --no-object-names --filter=blob:none PIN` and `git cat-file --batch-check='%(objecttype)'`. The [source receipt](results/fifteenth/blobs.csv) counts distinct blob IDs within each repository. The 153,787 regular Java file occurrences use 53,874 distinct parent blobs summed across repositories. The 185 distinct after-image blobs of modified production files are used only for target extraction and verification. The union is 53,986, as blobs can recur in other parent trees. Every object passed the Git blob hash check and every parent matched its SHA-256 Java manifest. Trees and non-Java objects were not counted as Java inputs.
* Replaying the four-field hashes, pairs, census, overlap, observation and opaque tables produced byte-identical copies. Both the original 4,728 historical records and the compact fingerprint replay agreed. The overlap check also used the 9,066-report peer catalogue and the 3,356-report casebook. No cross-project match was found by these checks. HOP-4028 and HOP-4224 share normalized log words and a pre-change blob. The primary cohort keeps either when eligible. The unique analysis excludes both.
* Two input handling fixes preserved the selection rules. The previous loader indexed the first issue of the empty Taverna page. We now check the cached zero count and empty list explicitly after the page audit. Git's parent display tried to read an unrelated Scala blob in Sedona. We now compare the exact list of parent revisions using `git rev-parse FIX^@`. All 91 fixes have exactly the expected single parent. No source was substituted.

## What was measured

The archived prior pipeline was replayed on the pinned inputs with its historical controls. Prior scores, graph features and the new text features use pre-fix data. Edits determine eligibility and labels. For each of the 91 reports, the limited view takes the first six matched log methods and ten matched frame methods. The all-roots view keeps every match and the parsed positions. Both retain every regular Java file and method in the parent, including tests and zero-prior competitors. The prior candidate union also preserves prior-only keys. Role and reach flags describe static relationships. They cannot establish that an observed request took any of the paths.

Analysis used JDK 21 with processing disabled, an isolated project class path, the initializer-aware observer and loop controls. No subject build, application, plug-in or annotation processor ran. We checked the two views for identical tree IDs, source and graph digests, declarations, nodes, edges and invocation counts. Their root hashes are checked against the respective inputs. The [variable audit](results/fifteenth/variable-census/cases.csv), [path witnesses](results/fifteenth/variable-census/paths.csv) and [loop audit](results/fifteenth/variable-census/loops.csv) retain per-report details. A complete manifest does not imply perfect type resolution. Missing dependencies and quoted or stale source locations can affect binding.

The registered score sums 1/(10 + rank) for the supplied bonus, graph mass and body boundary models. In every component and in the final list each tie receives the last position in its block. A hit requires at least one uniquely mapped edit at rank 1 through 10. A rank of zero denotes no mapped edit and counts as a miss. The primary target is the ceiling of four fifths of the registered denominator. The other seven arms and subgroup comparisons are exploratory.

## Coverage before the transfer comparison

[Gate by group](results/fifteenth/fifteenth-gate.csv) · [Stage counts](../results/fifteenth-stages.csv) · [All candidates](results/fifteenth/methods.tsv.xz) · [Target keys](results/fifteenth/targets.tsv.gz)

| Unit summed over parent revisions | All 91 | Primary 8 |
|---|---:|---:|
| Regular Java file occurrences | 153,787 | 15,510 |
| Declared methods | 1,343,343 | 158,570 |
| Bound methods | 1,337,097 | 157,807 |
| Call sites visited | 9,958,095 | 1,176,368 |
| Bound to project source | 4,687,764 | 575,565 |
| Other bindings | 2,079,946 | 233,509 |
| Uncertain sites | 3,190,385 | 367,294 |
| Unvisited sites | 0 | 0 |
| Bound variable accesses | 13,992,517 | 1,726,990 |
| Unbound accesses | 325,630 | 41,077 |
| Prior pool | 96,663 | 12,289 |
| Additional methods | 1,246,682 | 146,281 |
| Total candidates including prior-only names | 1,343,345 | 158,570 |
| Edited method keys | 403 | 20 |
| Present in prior pool | 199 | 16 |
| Unique matching source declarations | 402 | 20 |
| Mapped in the combined pool | 403 | 20 |

The declaration and combined counts differ. Two keys were present only in the prior pool, one each in METAMODEL-1127 and REEF-200. The latter was itself the edit. The historical method key for `loadCLRBridgeDLL` covers lines 92–190. The [pinned Java file](https://github.com/apache/reef/blob/4f0ecf499989be903298e7993d9474041741f9ef/lang/java/reef-bridge-java/src/main/java/org/apache/reef/javabridge/LibLoader.java#L92-L98) contains stray text on line 96 and the parent has two syntax diagnostics. No source was repaired for this test. Fifteen parents produced 861 syntax diagnostics in total, none in the primary cohort. Other diagnostics remain in all 91. Coverage of the file list does not guarantee a buildable checkout or a complete dependency graph.

The all-root and limited-root views each contain the full inventory above. We verified 182 stream hashes, the Git trees, the corresponding input root hashes and each pair of graph digests. As a storage check, local decoding and deterministic recompression reproduced all 542,699,953 bytes of the compressed graph streams from 301,380,854 bytes of packed streams plus sidecars. Git contains the numerical replay, paired features for every method, target names and the path ledgers. Rebuilding the compiler streams requires the source inputs.

## What can be lost before ranking?

[Available text](results/fifteenth/observations.csv) · [Paired loss tests](results/fifteenth/retention.csv) · [Registration and timestamps](../results/fifteenth-observations.csv) · [Earlier wave](FOURTEENTH-QUALITY.md) · [Rank comparison with the two root budgets](ROOT-RETENTION.md)

The 91 reports contained 486 recognizable log lines. Exactly 38 reports have just one. Only 14 have a recognized full date, one includes an explicit offset and none repeats a named request identifier on distinct lines under the registered rules. Ordering the lines does not establish a shared execution. In 56 descriptions we recognized 1,491 Java frame occurrences. Eleven descriptions include a recognized cause line and six include an explicit frame elision. The independent location parser accepts a wider syntax and found 1,090 positions in 58 reports.

At least one logger method matched in 45 reports and one stack method in 47. There were 31 with both, 14 with only logging, 16 with only a stack match and **30 with neither**. This describes the two matchers. A report without such a match may still include a usable location or error message. The limited graph started with seven fewer logger matches in three reports and 36 fewer stack matches in eight. All eight primary reports have a matched logger by construction. Six also have matched stack methods.

The [replay](../atlas/fifteenth_quality.py) verifies the original ordered method lists against the frozen roots before rerunning the same matchers. Each row below changes just one type of text. Recheck the line syntax after shortening. Keep the 91 reports fixed. The difference is in percentage points of reports with at least one matched method of that type. Intervals use 20,000 project resamples. Two-sided sign flips use each of the 16 projects as a block.

| Input intervention | Original | Retained | Difference | 95% interval | p |
|---|---:|---:|---:|---:|---:|
| First accepted log only | 45 | 36 | −9.89 | −23.08 to −1.14 | 0.125 |
| First 64 characters of each | 45 | 8 | −40.66 | −54.06 to −25.71 | 0.00098 |
| First 128 characters of each | 45 | 27 | −19.78 | −32.04 to −8.24 | 0.00781 |
| First 512 characters of each | 45 | 45 | 0 | 0 to 0 | 1 |
| Remove the 2,000 character limit | 45 | 45 | 0 | 0 to 0 | 1 |
| First frame only | 47 | 28 | −20.88 | −26.79 to −13.33 | 0.00391 |
| First five frames | 47 | 37 | −10.99 | −16.67 to −4.55 | 0.03125 |
| First ten frames | 47 | 42 | −5.49 | −11.11 to −1.19 | 0.125 |

The 128-character intervention lost 35 of 95 logger methods. At 512 the report count stayed constant but UNOMI-709 lost one of its three methods. Only one accepted line exceeded 2,000 characters. Restoring those 17,205 characters did not change any ordered logger match. The intervals and discrete tests answer different questions and can disagree in small samples. Repeated comparisons are exploratory. Some losses are monotone by construction. A stable count does not establish equivalence.

These interventions cannot measure the fraction of all original application events captured or the ranking effect of arbitrary new text. The [separate RCAEval checks](SERVICE-QUALITY.md) use service-level injections. They provide no estimate of production capture for Apache Jira.

## What was locked and what was checked independently?

[Source inputs](results/body/fifteenth/source.csv) · [Prediction hashes](results/transfer/predictions.csv) · [Independent score reconstruction](fifteenth_verify.py) · [Feature input check](seal_inputs.py) · [Table verification](../atlas/transfer_check.pl)

The SHA-256 of the policy is `1cd0afaa2bb0cddff9a19f74c27ec7eed6595a5b9c2fb36d4e1844230f7d9ef6`. The [policy](results/transfer/policy.json) pins both weight tables and the historical development ledger. The [independent verifier checkpoint](https://github.com/moleus/cpg_rca/commit/11438b72f72d4a650d0f956693fe9051bf48a5d7) precedes new eligibility. The verifier reproduced the 632 historical model-by-report scores and ranks. The two graph replays with and without extraction reproduced 1,274 diagnostic ranks on all 91 new reports. The body projection covered all 158,570 candidates of the eight registered reports, with no bad spans or missing declarations. Twenty-two rows had empty terms.

The 64 new full-vector receipts were published under commit `ac29232c211024f953995b74067eb5ab991c0807`. The SHA-256 of predictions.csv is `be37c3e4b7cb118edd367e37eb68fbca1aeac693b5ba2db1e0be6150221c4f11`. We checked the remote branch, its ancestry and the bytes of both files before running evaluation. None of the 64 tenth positions was tied. An independent implementation reconstructed every score digest and, after evaluation, every target rank and the 640 leaders. A third check in Perl reproduced the development decision and all group counts.

For an additional input check, we passed only the set of frozen issue keys to the prediction stream. Its Python data-file reads comprised 13 inputs in the checked formats. These were the source receipt, eight term matrices, method archive, parent census and two coefficient files. This reproduced predictions.csv byte for byte without eligibility values, the evaluation ledger or target names as labels. This check covers the scoring stage and the listed file formats. It does not certify upstream extraction or prove that text in a ticket could never reveal the answer. The separate [location audit](ROOT-RETENTION.md#can-a-message-already-name-the-answer) found no explicit non-stack coordinate in these eight under its rule.

The policy was fixed before this intake. The cohort was defined with edit information and the earlier diagnostics necessarily had access to targets. Anyone with access to the underlying data could inspect that information. The seal guarantees a verifiable order of publication for the transfer comparison. It is not a double-blind experiment.

## Reproduction on a fresh output directory

Use the [collection and locked comparison](../fifteenth-inputs.md) and [thirteenth-wave environment](../thirteenth-inputs.md). The chain assumes the archived receiver model inputs, its evidence readers, prior training caches, the Jira pages, the peer projections and the pre-fix Git histories. The Perl transfer checks use published tables and require no compiler cache. Use JDK 21, the original one-thread numerical environment and the same prior inputs. Work from the atlas directory. Use a disposable checkout for regeneration, an external `BODY_CACHE` and fresh `RUN` and `WHOLE_CLASSES` directories.

```sh
set -eu
export W RUN BODY_CACHE ATLAS_INTAKE=fifteenth PYTHONHASHSEED=0
export PYTHONPATH="$PWD:$PWD/whole:${PYTHONPATH:-}"
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 LOKY_MAX_CPU_COUNT=1
export GIT_NO_LAZY_FETCH=1 GIT_NO_REPLACE_OBJECTS=1
export WHOLE_CLASSES="$RUN/classes"
D="$W/prospective-fifteenth"
T=whole/results/fifteenth
mkdir -p "$D" "$RUN" "$T/variable-census"
prove atlas/transfer_check.t
perl atlas/transfer_check.pl development
python3 -B whole/fifteenth_verify.py historical "$BODY_CACHE"
```

First run the page, tree, link, census and overlap checks in the intake protocol. The smaller overlap check is also available for reproductions that have only the new mirrors. The filtered tree replay populates only the needed Java blobs in batches of at most 4,000 object IDs. This batch size limits the transport request, never the number of files. For an offline recheck the last column of each request on stderr must be zero.

```sh
python3 -Bm atlas.ninth "$W" fetch
python3 -Bm atlas.fifteenth_blobs "$W" > "$RUN/blobs.csv"
cmp "$RUN/blobs.csv" "$T/blobs.csv"
for repo in $(cut -d, -f1 "$T/blobs.csv" | tail -n +2)
do
  JAVA_TOOL_OPTIONS="-XX:ActiveProcessorCount=1" python3 -Bm atlas.ninth "$W" projects "$repo"
done
python3 -Bm atlas.ninth "$W" prior
perl atlas/ninth_gate.pl --fifteenth "$D" > "$RUN/intake-gate.csv"
cp "$D/eligibility.csv" "$D/root-counts.csv" "$RUN/intake-gate.csv" "$T/"
```

Compare and publish cohort membership before the full graph passes. The cloud replay partitioned the same manifests by repository. Each repository had one pass per view, with one worker per lane. Temporary streams used shared memory and were archived losslessly. The same commands run sequentially on sufficient disk.

```sh
python3 -Bm atlas.fifteenth_quality "$W"
python3 -Bm atlas.variable_census "$W" build
for view in prior all
do
  python3 -Bm atlas.ninth_graph "$W" "$view"
  python3 -Bm atlas.ninth_score "$W" "$view"
  cp "$D/$view-audit.csv" "$D/$view-summary.csv" "$T/"
done
python3 -Bm atlas.variable_census "$W" audit
cp "$D"/variable-census/*.csv "$T/variable-census/"
perl atlas/ninth_gate.pl --fifteenth "$D" prior all > "$T/fifteenth-gate.csv"
(cd whole && python3 -B ninth_replay.py --fifteenth --extract "$W" && python3 -B ninth_replay.py --fifteenth)
perl atlas/recent_stages.pl fifteenth > "$RUN/stages.csv"
cmp "$RUN/stages.csv" results/fifteenth-stages.csv
python3 -Bm atlas.body_project "$W"
mkdir -p whole/results/body/fifteenth
cp "$BODY_CACHE/fifteenth/source.csv" whole/results/body/fifteenth/
python3 -B whole/transfer.py seal "$BODY_CACHE" whole/results/transfer
python3 -B whole/fifteenth_verify.py seal "$BODY_CACHE"
python3 -B whole/seal_inputs.py "$BODY_CACHE"
```

Publish and verify the prediction commit before the final commands. The seal contains the candidate order, pool size, all score hashes, threshold and tie counts without target flags. The independent Python implementation rebuilds both feature transformations and computes worst positions by summing distinct tie blocks in descending order. It reads no target archive in seal mode. The evaluation check also binds the targets by unique method names and compares all leaders through the full tied block. The independent Perl checker uses published tables only.

```sh
python3 -B whole/transfer.py evaluate "$BODY_CACHE" whole/results/transfer
python3 -B whole/fifteenth_verify.py evaluation "$BODY_CACHE"
perl atlas/transfer_check.pl evaluation
(cd whole && python3 -Bm unittest test_transfer test_fifteenth_verify test_fifteenth_lines test_root_retention)
python3 -B whole/fifteenth_lines.py "$W" "$RUN/locations"
diff -r whole/results/fifteenth-lines "$RUN/locations"
python3 -B whole/root_retention.py "$RUN/root-retention"
diff -r whole/results/root-retention "$RUN/root-retention"
```
