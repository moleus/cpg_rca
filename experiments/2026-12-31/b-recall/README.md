# Fixed-budget Java method retrieval · hypothesis B

**Decision.** Keep BM25 as the default. Test the capped expansion on a
larger, independently labeled cohort. Two additional issues entered the
first 50 in the initial study, both in Compress and both labeled through
insertion gaps. The independent project replication recovered none.

## Scope and evidence

This is a new real-data experiment using historical Apache Commons code,
original JIRA reports and Defects4J labels. It does not estimate recovery
on the previously observed set of 561 misses. No learned ranking, graph,
fix-derived query, test input or patch-based candidate selection is used.
The synthetic cases in the unit tests are excluded from every table.

The [protocol](PROTOCOL.md) was frozen in local commit
`728967201c112de247c6468950570f6743eeaf7f`, SHA-256
`f4abcca0b590955926379fb3e6837f2c9035849779ddf14fc92db7a2c07078fe`.
The [query guards](GUARD.md) and ranking code were locked in
`f11609ffc3b009e943dabb3be0ea04118013d91f` before predicting. The
[replication](REPLICATION.md) was specified after seeing the initial
outcomes and before retrieving those three additional projects, in local
commit `d546f61fc6eef89f723c2505c9bb92b34dbeec85`. These local
milestones document ordering. They are not independent public timestamps.
The public branch contains one reviewed snapshot of this directory.

## Methods and outcomes

A case is a unique issue within its project. All arms use the same
production Java methods at the buggy SHA, the same opening query and
exactly 50 distinct candidates. Text BM25 indexes identifiers and
subtokens, package, path, file, class, signature, Javadoc and body. CF
matches class and file names. Anchors add explicit method references,
stack frames, file lines and exact diagnostic literals. Cap limits each
class to three promoted methods, leaving BM25 slots unrestricted.
Promotion slots are 3, 6, ..., 45. Top1 cannot change. See
[retrieval.py](retrieval.py) for exact matching and tie rules.

Any labeled method counts as a hit. Unlabeled means absent from the
aligned benchmark diff, which is an imperfect proxy for a false candidate.
A new candidate lies outside the original BM25 top 50. Counts are paired.

### First cohort · 41 of 141 selected issues (29.1%)

| Arm | Top1 | Top5 | Top10 | Recall@50 hits | Methods found / 49 | New unlabeled / new |
|---|---:|---:|---:|---:|---:|---:|
| BM25 | 20 | 24 | 28 | 33 | 40 | 0 / 0 |
| CF | 20 | 24 | 28 | 33 | 40 | 111 / 111 |
| CF + cap | 20 | 24 | 28 | 34 | 41 | 24 / 25 |
| CF + anchors | 20 | 27 | 31 | 35 | 42 | 123 / 125 |
| CF + anchors + cap (primary) | 20 | 27 | 31 | 35 | 42 | 28 / 30 |

* Recall@50 rose from 80.49% to 85.37%, **+4.88 pp**, paired
  wins/losses 2/0, 95% project bootstrap [0.00, 12.77] pp. Two of eight
  baseline misses recovered, six missed by both. Method recall rose
  from 81.63% to 85.71%. There were 2,010 vs 2,008 unlabeled slots of 2,050.
* Top10 rose from 68.29% to 75.61%, **+7.32 pp**, 3/0, [2.04, 15.15] pp.
  All three gains had an explicit class-member reference. None had stack
  evidence. Two were already in the first 50. Only one newly admitted
  method reached the first 10. Five queries matched stack frames.
* Removing Compress gives zero recall gain. Excluding cases with insertion
  gaps leaves 22/26 for both at 50 and 19/26 vs 21/26 at 10.
  The cap trades a Lang recovery at rank 21 for a Compress recovery at
  rank 24. Uncapped and capped totals conceal this difference.
  Of 169 promoted methods in the primary arm, 156 were unlabeled.
* 42 initial reports failed the proposal or scope guards. Of 99 ranked,
  51 had missing or nonunique exact hunk context, six involved lines
  outside a method, one involved a file outside the index. The aligned
  cases span 104,450 method instances, median 2,106 per snapshot. Nine
  reports required rewinding one or more opening fields.

### Independent replication · 13 of 65 selected issues (20.0%)

All five arms hit 5, 10, 10, 10 issues at ranks 1, 5, 10, 50 and found
13 of 17 methods. The primary arm recovered **0 of 3** misses with 0 losses.
Top10 and Recall@50 were both 76.92% for both arms. Bootstrap deltas are
[0, 0] pp because there were no discordant outcomes. This gives little
information about the population effect. The primary arm added five
unlabeled candidates, versus 24 without the cap. Both had 637 unlabeled
slots of 650. All three misses were in JxPath, including a two-method
case where a diagnostic and symbol identified no relevant top-50 method.

Of 65 selected, 12 failed input guards and 15 CSV archives exceeded the
client's 30,000,000-byte per-source ceiling. Of 38 ranked, 17 failed
hunk alignment, six crossed method scope and two missed a source file.
CSV contributed no evaluable cases. Five queries required rewinding.

| Cohort | Project | Eligible | Top10 BM25 → primary | Recall@50 BM25 → primary |
|---|---|---:|---:|---:|
| Initial | Codec | 4 | 2 → 3 | 3 → 3 |
| Initial | Collections | 7 | 5 → 6 | 7 → 7 |
| Initial | Compress | 11 | 6 → 7 | 6 → 8 |
| Initial | Lang | 10 | 7 → 7 | 9 → 9 |
| Initial | Math | 9 | 8 → 8 | 8 → 8 |
| Replication | Cli | 7 | 7 → 7 | 7 → 7 |
| Replication | JxPath | 6 | 3 → 3 | 3 → 3 |

## Uncertainty and costs

The intervals resample paired project totals 10,000 times using seed
20261231, weighting by issue count. Five and two clusters are too few
for strong inference. Leave-one-project-out initial deltas ranged from
0 to 6.45 pp at 50 and 5.41 to 9.68 pp at 10. A supplementary two-sided
project sign-flip diagnostic gives p=1.00 and p=0.25 respectively.
Selection by strict patch alignment, a query guard that can exclude
innocent mentions and shared Commons conventions limit generalization.
Several projects have no observations with stack or file line evidence.

| Cohort | Ranked | BM25 median / p95 ms | Primary median / p95 ms | Blind pass s | Peak RSS MiB |
|---|---:|---:|---:|---:|---:|
| Initial | 99 | 31.55 / 97.70 | 35.72 / 109.46 | 48.50 | 168.84 |
| Replication | 38 | 3.17 / 20.25 | 4.07 / 22.18 | 3.27 | 58.09 |

Ranking latency includes the shared BM25 pass and each arm's own work.
Wall time includes parsing with a 1,024-file cache, all arms and local
writes. RSS is for the full blind process. A separate tracemalloc check
on the smallest, median and largest aligned snapshots includes ranking
allocations only. Its maximum was about 1.01 MiB and 0.24 MiB respectively.
These are single-machine measurements with cache and order effects.

## Provenance and reproducibility

* [Defects4J](https://github.com/rjust/defects4j/tree/8c16da8230843cdc918eaf4ddb449637f02b83c6)
  supplies public active-bugs tables and reverse source patches under its
  [MIT license](https://github.com/rjust/defects4j/blob/8c16da8230843cdc918eaf4ddb449637f02b83c6/license.txt).
  The initial archive was downloaded through the master ZIP endpoint
  and its embedded revision was verified. Replays fetch that exact SHA.
* [Apache Commons](https://commons.apache.org/) production source archives
  are retrieved from the corresponding public Apache GitHub projects
  at revision.id.buggy. The archives used carried Apache License 2.0.
  [Apache JIRA](https://issues.apache.org/jira/) provides report metadata
  with changelog. Reuse is subject to the source terms. No source archive,
  report text, patch, contributor metadata or access credentials are shipped.
  Tree-sitter and tree-sitter-java are MIT-licensed dependencies.
* Ranking reads only the original summary and description reconstructed by
  reversing complete field histories. No comments or later edits enter the
  query. Pre-fix snapshots can postdate the report. An evaluation-only
  GitHub Git commit metadata check confirmed that all 41 and 13 opening
  times precede the fixed committer timestamp and every buggy SHA is a
  direct parent of the fix. A reporter may still name the failing symbol
  or describe a potential cause.
* [labels.py](labels.py) reads the buggy (+) side of each reverse diff
  only at evaluation. Exact full-context matches anchor old lines. An
  insertion requires the same enclosing method on both sides. A mismatch
  discards the entire case. No label-based fallback or retuning occurred.
* [Paired cases](results/paired.csv) and [replication](results/replication/paired.csv)
  use 12-hex report-key digests. Rank 51 means absent at 50.
  Coverage and runtime JSON include data and blind ledger hashes.
  Timings vary across runs. Reconstructed reports can change upstream.
  Rerun in a clean local directory to preserve the published outputs.

### Commands

Use Python 3.12 on Linux, curl and the pinned packages. The first block
checks the generated homonym controls, reverse patch mapping and archived
outcome arithmetic offline after dependencies have been installed.

```sh
python3 -m pip install -r requirements.txt
python3 -m unittest -v
python3 verify.py
```

The optional full replay retrieves public inputs, stores them under
`private/` and regenerates `results/`. Keep the private cache local.
The benchmark ZIP is about 149 MB and historical source downloads are
additional. Respect source restrictions and rate limits. The last two
commands use a configured GitHub CLI for an independent timestamp check.

```sh
python3 acquire.py
python3 predict.py
python3 score.py
python3 replicate.py fetch
python3 replicate.py predict
python3 replicate.py score
python3 verify.py
python3 memory.py
python3 chronology.py
python3 chronology.py --replication
```

**Next test.** Lock the same arms on the complete original issue cohort
and report both new hits among historical misses and displaced positives.
Separate explicit symbol mentions from stack-only reports and pre-existing
changed lines from inferred insertion sites. Do not select only misses.
