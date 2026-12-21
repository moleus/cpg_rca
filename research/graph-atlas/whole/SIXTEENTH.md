# The sixteenth transfer test

**One of three difficult reports had a uniquely mapped edit in the Top 10.** All three would have been needed to reach the 80% target. The two outside the files named in recognized frames were both missed. All three methods tested here found the same single report. With three reports in two projects the result says little about the population success rate.

[Pre-registration](../sixteenth-inputs.md) · [Data quality and controlled truncation](SIXTEENTH-QUALITY.md) · [Independent source review](../sixteenth-review.md) · [All stage counts](../results/sixteenth-stages.csv) · [Evidence and score hashes](results/sixteenth/predictions.csv) · [Outcomes](results/sixteenth/evaluation/summary.csv)

| Set | Reports | Needed | Initialized | Fusion | Registered |
|---|---:|---:|---:|---:|---:|
| Primary | 3 | 3 | 1 | 1 | 1 |
| Without recorded duplicates | 3 | 3 | 1 | 1 | 1 |
| Outside recognized frame files | 2 | 2 | 0 | 0 | 0 |

## Which reports changed rank?

[Per-report ranks](results/sixteenth/evaluation/cases.csv) · [Tie blocks](results/sixteenth/evaluation/ranks.csv) · [Recognized signals](results/sixteenth/channels.csv)

| Report | Candidates | Initial rank | Fusion | Registered | What the graph reached |
|---|---:|---:|---:|---:|---|
| FREEMARKER-42 | 7,634 | 7,634 | 3,446 | 3,446 | Calls only |
| MARMOTTA-298 | 9,567 | 3 | 8 | 8 | Value, receiver and call |
| MARMOTTA-657 | 11,843 | 22 | 26 | 26 | Calls only |

* The FreeMarker target was absent from the first retrieval. Full enumeration restored its candidacy. Its initial score tied with 6,559 other methods. It remained far below the cutoff after fusion.
* MARMOTTA-298 was already a hit. The three-step witness enters the edited constructor via a different field from the one left uninitialized. Matching the developer's method does not prove a diagnosis.
* MARMOTTA-657 moved down four positions. Its call route alone did not expose how the expression reaching the database was constructed.

The locked extension recovered no additional record and recognized none of its supported patterns in these three reports. All three match matrices were entirely zero. The registered ranking therefore preserved fusion, including every tie. None of the nine score vectors had a tie at the tenth place. These results show a lack of support for this tier in the new sample. Its effect when activated remains unknown here. The initialized model already uses program features, so this comparison cannot isolate a general benefit of graphs over a plain text search.

## Audit trail and separation

1. [Collection verification](https://github.com/moleus/cpg_rca/commit/81a360db54084069c4c3e015e3c37ddeb61bb9e0) matched all seven collection tables, including eight Jira pages and the history and peer comparison. The previous history used the 4,728 published fingerprints extended with 91 cached records. There were 2,515 fixed reports, 85 with accepted logs, 32 with exactly one compatible linked change, 27 with an existing production Java modification. XMLBeans had zero pairs. The sample is selected, and the large jclouds contribution of 15 reports and 49,994 paths has no primary report.
2. [Eligibility](https://github.com/moleus/cpg_rca/commit/17da3dacd6d6be698ca3da2d33349957338b3ee5) was published before constructing the two graph views. Of 27 clean reports, six have no method label, ten have unresolved log locations, six have an edit at a logger and five are remote. Of the five, two have an edit in a recognized frame and three pass the strict off-frame screen. No file cap was used. [Flags](results/sixteenth/eligibility.csv) · [Roots](results/sixteenth/root-counts.csv) · [Gate](results/sixteenth/intake-gate.csv)
3. The standard prior step is label-aware for eligibility and reports prior ranks. It reproduced its legacy fit from the same 387 historical examples, checked 200 historical rankings, and used no new example for fitting. The initial ranks of the new intake were visible before the prediction commit. This was a prospectively locked comparison with an exposed baseline. The fusion weights and recovery policy were never re-estimated or selected on these reports.
4. [Scoring adapter](https://github.com/moleus/cpg_rca/commit/1c9479a4695d400fbe2672fc51490b6136b9e316) separated observation extraction from scoring. The six [locked digests](../results/sixteenth-lock.sha256) were verified. The accepted logs, allowed error headers, frames and recovered lines were the only report channels. The model received method features, frozen weights and parent source projections. No title, narration, patch, target key or file-of-fix flag was supplied to the scoring functions. Shared collection modules initialize metadata outside the scoring loop. The [runtime check](../atlas/sixteenth_guard.py) monitors selected Python file formats and subprocess commands inside that loop. It reproduced all nine receipts with ten data files. Upstream leakage remains possible.
5. The [published seal](https://github.com/moleus/cpg_rca/commit/25e4d5fe37c6c3893cae2edb0ca5a3c00f3d783b) preceded full graph rank diagnostics and comparisons with targets. It includes the [candidate archive](results/sixteenth/methods.tsv.xz), [parent projections](results/body/sixteenth/source.csv) and nine score hashes. The SHA-256 of predictions.csv is `9555db9bc7d53f228d77e982f13dfab909a429f8c030aa787b1bb3260c5284bf`. The branch head, ancestry and contents were verified before evaluation. The [locked code](../atlas/failure_signals.py) used the expanded matrix with `order(fusion, mat, rows, False)` and the [original fusion](transfer.py) weights. Scores were frozen across all 29,044 primary candidates. Sixteen candidates had no source terms. No spans were invalid.
6. [Full diagnostics](https://github.com/moleus/cpg_rca/commit/45a155339f87a30d7844f76a1cf42eb12d5ae3f6) and [independent reconstruction](https://github.com/moleus/cpg_rca/commit/adf704b9fe4d52fd16db9559896ee85214a7ff01) reproduced the candidate ordering, all 378 diagnostic ranks, the nine prospective score hashes and target ranks. A candidate gets the last rank of its tie block. A missing target gives zero and is a miss. Any uniquely matched edited method at ranks 1–10 is a hit. No historical outcomes were revised.

## Completeness and missing evidence

[Histories](results/sixteenth/histories.csv) · [Blobs](results/sixteenth/blobs.csv) · [Per-parent content](results/sixteenth/source-content.csv) · [Graph statistics](results/sixteenth/graphs.csv) · [Paired gate](results/sixteenth/sixteenth-gate.csv) · [Variable counts](results/sixteenth/variable-census/cases.csv) · [Witnesses](results/sixteenth/variable-census/paths.csv) · [Loop controls](results/sixteenth/variable-census/loops.csv)

The filtered histories retained all commits and trees at the seven pins. Batched requests covered 24,006 different parent Java objects summed by repository, 24,054 objects including the required modified production blobs. Each object's size, type and Git object hash were verified. Separately, each of 59,796 Java path occurrences was read and checked against its tree and manifest, for 267,539,123 bytes including repeated files. The extra content digest hashes sorted UTF-8 paths, each followed by a zero byte and the binary SHA-256 of its content. A second full read reproduced all 27 rows.

There were 27 complete pairs and no failed graph builds. The limited view starts from the first six matched log methods and ten stack methods. The expanded view uses every available match and keeps raw positions for a separate diagnostic. Both views agree on every parent, file inventory, graph digest and method inventory. The following counts are per pass.

| Checked quantity | Result |
|---|---:|
| Parsed Java paths including tests and examples | 59,796 |
| Method declarations / bound identities | 446,157 / 446,124 |
| Graph nodes / edges | 7,310,511 / 10,003,531 |
| Invocation sites / unvisited | 2,230,024 / 0 |
| Resolved to source / other / uncertain | 1,120,636 / 370,059 / 739,329 |
| Syntactic variable declarations / unmapped | 828,181 / 81 |
| Bound / unbound variable accesses | 2,088,182 / 104,086 |
| Syntax / attribution diagnostics | 50 / 1,036,591 |

Five snapshots had syntax errors. Every snapshot had attribution errors. Static analysis used an isolated class path and no project builds. Consequently full enumeration can coexist with unresolved types and calls. The 81 missing variable links comprise 37 locals, 34 parameters and ten fields. Both projections kept all 117 edit keys, including the absence of a witness. [The 468 path rows](results/sixteenth/variable-census/paths.csv) cover two views and two path modes.

Initial retrieval found 76 edit keys in 13 reports and contained 26,838 candidates. Full enumeration added 419,319 declarations, with no unmatched prior keys. All 117 edits in the 21 labelled reports have a unique method and an expression in both views. The six remaining reports have no key and were retained as misses. The expanded view reached 18 keys through value paths and 21 with receiver edges, versus 16 and 19 in the limited view. The extra paths were all outside the difficult group. Across the entire intake the initialized and supplied diagnostic each had five hits. The historical hard path filter had two and lost four initial hits. See [the data quality audit](SIXTEENTH-QUALITY.md) for what the missing labels and improved call counts mean.

## Checks from the published tables

Use a complete checkout of the research directory, or supply the tracked historical review CSV files as well when using a sparse checkout. Use the same Python environment as for the other waves and include both the atlas directory and its whole directory in PYTHONPATH. Source replay additionally requires the local caches.

```sh
export PYTHONPATH="$PWD:$PWD/whole:${PYTHONPATH:-}"
shasum -a 256 -c results/sixteenth-lock.sha256
prove atlas/checkpoints.t atlas/sixteenth_sources.t atlas/sixteenth_review.t
perl atlas/ninth_gate.pl --sixteenth whole/results/sixteenth prior all | cmp - whole/results/sixteenth/sixteenth-gate.csv
perl atlas/recent_stages.pl sixteenth | cmp - results/sixteenth-stages.csv
python3 -Bm unittest atlas.test_sixteenth
(cd whole && python3 -Bm unittest test_sixteenth_quality && python3 -B ninth_replay.py --sixteenth)
python3 -B whole/sixteenth_verify.py
```

## How to reproduce

Work in a disposable checkout of the atlas directory. Use the [prior setup](FIFTEENTH.md#reproduction-on-a-fresh-output-directory) with its historical feature caches, the original project and report readers, the evidence projections, JDK 21 and fresh work and body cache directories. These are dependencies for replay from source. The offline checks below need only the published research tables. The Java compiler is used for static analysis with annotation processing disabled. No Apache application or build runs.

```sh
set -eu
export W RUN BODY_CACHE ATLAS_INTAKE=sixteenth PYTHONHASHSEED=0
export PYTHONPATH="$PWD:$PWD/whole:${PYTHONPATH:-}"
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 LOKY_MAX_CPU_COUNT=1
export GIT_NO_LAZY_FETCH=1 GIT_NO_REPLACE_OBJECTS=1
export WHOLE_CLASSES="$RUN/classes"
I="$W/sixteenth"
D="$W/prospective-sixteenth"
T=whole/results/sixteenth
mkdir -p "$D" "$RUN" "$BODY_CACHE" "$T/variable-census"
shasum -a 256 -c results/sixteenth-lock.sha256
```

Repeat the [seven input checks](../sixteenth-inputs.md#recheck-the-collection) and keep all seven pinned histories. Use the published history ledger for earlier waves. The pin script obtains full histories with blob filtering. Then verify the Java batches, confirm the prior and compare eligibility before running the full projections.

```sh
python3 -Bm atlas.ninth "$W" fetch
python3 -Bm atlas.fifteenth_blobs "$W" > "$RUN/blobs.csv"
cmp "$RUN/blobs.csv" "$T/blobs.csv"
python3 -Bm atlas.sixteenth_sources "$W" "$RUN/source-content.csv"
cmp "$RUN/source-content.csv" "$T/source-content.csv"
python3 -Bm atlas.variable_census "$W" build
python3 -Bm atlas.ninth "$W" projects
python3 -Bm atlas.ninth "$W" prior
for f in eligibility root-counts
do
  cmp "$D/$f.csv" "$T/$f.csv"
done
perl atlas/ninth_gate.pl --sixteenth "$D" | cmp - "$T/intake-gate.csv"
python3 -Bm atlas.fifteenth_quality "$W"
python3 -Bm atlas.sixteenth_observed "$W"
for v in prior all
do
  python3 -Bm atlas.ninth_graph "$W" "$v"
done
(cd whole && python3 -B ninth_replay.py --sixteenth --extract "$W" --features-only)
```

For a nonempty primary cohort only, execute these steps before the label comparison. Run in an isolated regenerated output directory for a fresh seal. With published receipts already present the commands check them without replacement.

```sh
python3 -Bm atlas.body_project "$W"
cmp "$BODY_CACHE/sixteenth/source.csv" whole/results/body/sixteenth/source.csv
shasum -a 256 -c results/sixteenth-lock.sha256
python3 -Bm atlas.sixteenth_predict "$W"
python3 -Bm atlas.sixteenth_guard "$W"
```

After the prediction commit is verified, use the following commands. The second feature extraction must reproduce both the graph statistics and the complete unlabelled candidate archive. The diagnostic ranks are recomputed by Python and Perl.

```sh
for v in prior all
do
  python3 -Bm atlas.ninth_score "$W" "$v"
  for suffix in audit summary
  do
    cmp "$D/$v-$suffix.csv" "$T/$v-$suffix.csv"
  done
done
python3 -Bm atlas.variable_census "$W" audit
for f in cases controls loop-controls loops paths
do
  cmp "$D/variable-census/$f.csv" "$T/variable-census/$f.csv"
done
mkdir -p "$RUN/replay"
cp "$T"/eligibility.csv "$T"/*-audit.csv "$T"/*-summary.csv "$RUN/replay/"
(cd whole && python3 -B ninth_replay.py --sixteenth --folder "$RUN/replay" --extract "$W")
cmp "$T/methods.tsv.xz" "$RUN/replay/methods.tsv.xz"
cmp "$T/graphs.csv" "$RUN/replay/graphs.csv"
gzip -dc "$T/targets.tsv.gz" > "$RUN/expected.tsv"
gzip -dc "$RUN/replay/targets.tsv.gz" | cmp - "$RUN/expected.tsv"
python3 -Bm atlas.sixteenth_evaluate "$W" 25e4d5fe37c6c3893cae2edb0ca5a3c00f3d783b "$RUN/evaluation"
diff -r "$T/evaluation" "$RUN/evaluation"
```

Finally, use the historical independent coefficient implementation to reconstruct every prospective score. The extra tier in this specific cohort can be independently verified by its all-zero matrix hashes. A future cohort with nonempty tiers would require the original lexical inputs too.

```sh
python3 -B whole/sixteenth_verify.py "$BODY_CACHE"
SIXTEENTH_INPUTS="$I" prove atlas/sixteenth_review.t
```

The graph streams were stored in temporary shared memory. Local compressed archives reproduced all 54 main streams and sidecars byte for byte. Compressed copies of the 38 working prior graphs and six SQLite caches were separately verified. A cold environment must re-fetch filtered mirrors and restore or regenerate working caches before using the source commands. No raw Jira descriptions or source blobs are distributed in this release.
