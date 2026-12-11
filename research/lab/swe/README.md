# SWE-bench issue localisation: does a code graph help?

Question. Given only the issue text of a real bug, does a code graph (import, call, inheritance graph from Python `ast`)
rank the files and functions changed by the real fix higher than text ranking alone? And in which stratum: when the issue
already names the faulty file or function ("loud"), or when it does not ("hidden")?

## Data
`princeton-nlp/SWE-bench_Lite` (test, 300 instances) and optionally `princeton-nlp/SWE-bench_Verified` (500). The dataset
revisions are pinned in `run.py` (`DATASETS`). Every repository is cloned once per job; the tree at `base_commit` is read with
`git ls-tree` and `git cat-file`. Code of these repositories is only parsed with `ast`, never executed. Parsed summaries are
cached per git blob SHA.

## Candidates and ground truth
Candidates are all `.py` files at `base_commit` except tests, `conftest.py`, docs and examples (`parse.is_candidate`);
functions are all `def` in those files. Ground truth (`gold.py`, scoring step only): non-test files changed by the gold patch,
and the innermost functions whose old line range holds a removed line; for pure additions the function that contains
the insertion point. Hunks outside any function (module or class level) give no function label; instances without any
function label are scored at file level only.

## Methods (`methods.py`, `pipeline.py`; no access to the patch)
- `random` (analytic), `path_mention`, `bm25_text` (own numpy BM25, k1=1.2, b=0.75, identifiers split on snake and camel case),
  `symbol_mention` (IDF-weighted match of issue identifiers to definition names), `fused_text` (RRF, k=60, average ranks for ties).
- Graph variants on seeds `F` (top-20 files / top-50 functions of `fused_text` with their normalised fused score) and `E`
  (explicit: files named by path or dotted name or traceback frame, plus top symbol matches; functions of traceback frames plus
  top-30 symbol matches). `g_ppr_{und,dir}_{d85,d50}_{F,E}`, `g_nbr_{F,E}` (seeds, 1-hop, 2-hop), `g_rerank_*`
  (fused score + lambda x mean seed score of neighbours; lambda 0.5 main, 0.25/1/2 sweep, `out` = callee/imported direction).
  All graph rankings break ties by the `fused_text` score. If an instance has no explicit seed, `_E` variants equal `fused_text`.
- Controls: `ctl_rewired_s1..3` (degree-preserving edge swaps), `ctl_relabel_s1..3` (random node permutation), `ctl_reversed`
  (transposed directed graph), `ctl_popularity_{degree,size}` (no issue information), and the oracle table (share of gold files
  within 0/1/2 hops of explicit seeds, real against rewired graphs).
- Graph: file level has import, call and inheritance edges; function level has call, inheritance and containment edges
  (class nodes are graph nodes but not candidates). Calls are resolved by simple name resolution (same module, imported names,
  `self` methods through base classes, unique repository-wide names). Resolved fractions are reported.

## Strata (labels used only for scoring)
`loud`: a gold file has an unambiguous rank 1-3 in `path_mention` or `symbol_mention`; `hidden`: no gold file is named (basename with `.py`,
path, dotted module or any top-level symbol name absent from the text); `middle`: the rest. Also: traceback or not, and whether the gold
file is the deepest repository frame, some frame, or absent from the traceback; per repository; function-level `fn_named`.

## Metrics
Tie-aware (exact expectation under random tie-breaking) Top-1/3/5/10 and MRR of the first gold, "all gold in top-k", bootstrap 95% intervals
(1000 resamples, seed 0), paired differences against `fused_text` and against the mean of the three rewired / relabelled controls,
counts of cases helped and hurt (expected rank of the first gold improved or worsened).

## Run
Edit `research/lab/swe/RUN` (`datasets=lite` or `lite,verified`, `max` per repository, `repos`, `budget` in minutes) and push; the workflow
`lab-swe.yml` runs one job per (dataset, repository) and a `collect` job (`summary.md`, `summary.json`, `per_instance.jsonl.gz`).
Local smoke test (seconds, shallow fetches of single commits):
`python -m research.lab.swe.run --dataset lite --repo pallets/flask --workdir /tmp/w --out /tmp/o --shallow`.
Per-instance records keep the tie-group tuple (first and last gold group start, size, gold count) of every method, so strata can be redefined
without a re-run: `python -m research.lab.swe.collect <dir with *.jsonl.gz> <out>`.
