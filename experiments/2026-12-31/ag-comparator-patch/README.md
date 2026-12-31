# Compare call graphs against an independent edge set

The historical comparator reported a tie of **1/1 vs 1/1** on the synthetic regression below. The patched command reports **1/2 for the local graph and 2/2 for the Joern-format input**. It counts every distinct recorded pair, including the pair that the old filter removed.

This is a comparator test. The loader, Java parser and local graph are from the pinned repository. The tiny Java source, oracle and Joern TSV are synthetic. No Joern run, production trace, benchmark rerun or estimate of either producer's accuracy is implied.

## Source and scope

The experiment branch starts at `f8bb418fc3eeb514f4b1dfc1fdce8040470fe3e8`. That tree lacks the Joern comparator. Its `eval/compare.py` compares service snapshots and is untouched. The patch targets [the historical calls command](https://github.com/moleus/cpg_rca/blob/a420a295b51645721ddcfb84da61d83941045bf5/research/flow/joern/compare.py#L82-L143). The same comparator blob `5da76ef3b62fedf4d376ee4d58cdcde56fb5e11f` also appears at `33d7729f74f64694450364387996740688355dbb`.

The old loop selected cases from Joern method rows. It then used [already projected pairs](https://github.com/moleus/cpg_rca/blob/a420a295b51645721ddcfb84da61d83941045bf5/research/flow/bench.py#L130-L137) and let the local graph and a test-path heuristic decide which pairs counted. In the toy, an abstract call makes the heuristic accept a missing link as explainable. The old loop retained only the local hit.

## Reproduce locally

From the repository root, with Git and CPython 3.12.14, ensure the pinned historical object is available. The fetch below is only needed in a shallow clone that lacks the object.

```sh
exp=experiments/2026-12-31/ag-comparator-patch
rev=a420a295b51645721ddcfb84da61d83941045bf5
git cat-file -e "$rev^{commit}" || git fetch --depth=1 origin "$rev"
python3 -m venv .venv-ag
.venv-ag/bin/python -m pip install -r "$exp/requirements.txt"
.venv-ag/bin/python "$exp/verify.py"
```

The runner reads seven pinned Python files with `git show`, checks the comparator SHA-256, applies `compare.patch` in a temporary directory, runs both CLIs and checks the results. A complete local checkout and installed dependencies suffice offline. No files outside the experiment are patched in the checkout.

| Synthetic case | Observed edges | Local hits | Joern-format hits | Both endpoints mapped by both graphs | Local / Joern extras |
| --- | ---: | ---: | ---: | ---: | ---: |
| Two targets | 2 | 1 | 2 | 2 | 1 / 0 |
| Same oracle with one target absent from the local snapshot | 2 | 1 | 2 | 1 | 1 / 0 |
| Two cases, Joern rows missing for one | 4 | 2 | 2 | 2 | 2 / 0 |

## Output contract

The existing `python compare.py calls GRAPH.tsv FIXTURES.zip ...` invocation now writes `calls.v2.json` with schema `joern.calls.v2`, a per-case object and summed counts. It leaves legacy `calls.json` untouched. The other commands are unchanged. Timings and per-edge labels are omitted.

- **Cohort.** Use every case in the supplied fixtures, or pass `--cases-file NAMES.txt` with whitespace-separated case IDs chosen before either graph is read. For a sampled run, use the same preselected IDs used to export the sources. A missing case or absent edge list is `missing`, an explicitly empty list is `empty`. Both counts are reported. Neither contributes a fabricated edge or perfect score. A denominator of zero prints `n/a`.
- **All observed.** The denominator is the sum of unique directed fixture method-index pairs per case. Repeated rows increment `duplicates`. Self-calls and all observed dynamic targets stay in scope. Invalid indices fail. Each producer's `hits + misses + unknown = observed`. Coverage is `hits / observed`, including unresolved pairs in the denominator. This measures agreement with the recorded pairs, which can include compressed paths.
- **Both mapped.** The conditional diagnostic is `common_hits / common` on the subset where both producers uniquely identify both endpoints. It can change when a producer loses a method. Never use it as the headline rate.
- **Identity.** Each producer independently matches a unique fixture-relative path, positive start line and method name within the case. Ambiguous overloads, absent endpoints and external-only targets remain unknown. Strict matching can lower coverage relative to the old nearest-line and lambda heuristics. Joern C and L rows are deduplicated. The four-hop allowance applies only through local methods without a source line. External and dangling nodes cannot act as bridges.
- **Extras.** Per producer, count distinct unobserved, resolved outgoing pairs from mapped oracle callers. External, ambiguous and dangling destinations count separately as `unresolved_predictions`. Unexecuted branches can produce legitimate extras. An incomplete trace cannot establish precision. Local target enumeration expands the pinned `FlowGraph.can_call` cache, covered by an equivalence test. Recheck that adapter if the graph implementation changes.

## Local verification

All 12 experiment tests passed, including 16 two-edge hit combinations, duplicate and missing observations, multiple dynamic targets, collisions, external and missing methods, bounded traversal and a byte-for-byte JSON check across order and hash-seed changes. The existing suites also passed separately, 38 tests under `tests/` on the branch base and 8 in `research/scale/test_scale.py` on the historical pin. Those suites do not exercise this patch.

The existing suites used pytest 8.4.2, networkx 3.6.1, pydot 4.0.1, graphviz 0.21, pandas 2.2.3, matplotlib 3.10.8, scipy 1.17.0, pyarrow 21.0.0 and the versions in `requirements.txt`. Only the three pinned dependencies in that file are needed for the experiment.
