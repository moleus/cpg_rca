# Workload noise ablation

Replay real healthy Online Boutique telemetry blocks from the same RCAEval case; prefer a preceding independent healthy window and report when the original baseline is reused. For traced RPCs, keep observed traces with an observed root and all observed spans in the donor window in one block. Where log correlation is available, assign matching records to that trace block. Unlinked logs are real background observations, not verified members of those traces.

Compare clean data, the same additional traffic on both sides, independent random healthy traffic mixes on both sides, and an incident-only traffic burst. Compare all methods on the same random samples. Each level adds nominal 30-second blocks equivalent to 90, 300 or 600 seconds; actual added record and edge counts are reported because load varies. Seeds are deterministic. Healthy-only pairs measure nuisance rankings in the absence of injected faults (not a calibrated false-alarm rate: the ranker always proposes candidates). Report paired top-1/top-3/MRR and per-case deterioration versus clean, averaging seeds within each case before aggregating. Missing evidence remains a miss. Report donor coverage and baseline reuse.

This is an offline telemetry replay, not a fresh Online Boutique deployment or a live load-generator experiment. It cannot model resource contention, changed failure manifestation, lost telemetry, or new requests not present in the corpus. It preserves within-trace ordered log pairs where available, but deliberately excludes uncorrelated temporal adjacency from the primary experiment. No label is used to select traffic or score candidates. The source-graph/build correspondence is unverified, as in the parent experiment. Healthy-only pairs are sampled from a pre-injection window, not proof that all donor requests succeeded. The program reports no accuracy until replay completes.

## Trace controls

The seven original methods retain their scores. Three new methods each add one channel to the same log baseline:

| Method | Trace evidence |
| --- | --- |
| `logs_rpc_marginals` | Change in each target's incoming count. Caller identity is removed. |
| `logs_rpc_marginals_normalized` | Change in each target's share of all observed edges. Caller identity is removed. |
| `logs_rpc_normalized` | Change in each target's share within each caller. Contributions are summed by target. |

The normalized methods do not fit parameters from fault labels. The edge method is invariant to a separate positive scale factor for each caller in each window. It needs positive caller totals in both windows. It cannot diagnose a missing sole edge when its caller has no other observed outgoing calls. Small callers can contribute noisy shares.

Twenty fixed target permutations test the role of correct service identities. The same mapping is used for every case and every scenario within a dataset. It preserves caller degrees and the target-degree multiset. It does not preserve the degree of each named target. This is not a strict graph rewiring test with fixed node marginals.

The report contains paired differences and 95% bootstrap intervals. It averages workload seeds within each incident, then resamples incidents. Permutation seeds do not increase the incident count. Results are exploratory on the same corpus. The intervals are conditional on that corpus and do not resolve dependence between related faults.

## Evidence gates

An empty sequence channel is reported as `NOT_EVALUABLE`. Schema fields, recognized identifiers, timestamp ties, matched logs, and extracted pairs are reported for each case. Missing correlation and timestamp precision must be fixed in the input data before this experiment can test ordered log chains.

Healthy-only `nonempty` is ranker activation. It is not false-positive rate. A separate detection test needs healthy calibration data and a fixed abstention threshold.

Each replay row reports actual added log and edge counts and their ratios to the original windows. The output also records the data revision and input file hashes. See [the experiment log](EXPERIMENT_LOOP.md) for hypotheses, runs, results, and the next step.

## Run

Install Python 3.12 and `pyarrow==21.0.0`. Use the source-graph archive and checksum in `.github/workflows/workload-noise-ablation.yml`.

```bash
python -m unittest discover -s tests -p test_graph_controls.py -v
python -m unittest discover -s tests -p test_workload_noise_controls.py -v
python -m research.workload_noise_ablation --self-test
python -m research.workload_noise_ablation \
  --artifacts ob-artifacts-master --cache /tmp/noise-data \
  --dataset RE3-OB --output result-RE3-OB.json
```

Use `--dataset RE2-OB` for the second suite. The workflow runs both suites. Documentation-only commits do not start a new replay.

## Audit a completed run

Download `result.json` from each old and new workload artifact. Use the pinned `cases.parquet` from the replay cache:

```bash
python -m research.summarize_workload_controls \
  --before old-result.json --after new-result.json \
  --cases /tmp/noise-data/cases.parquet --output audit-summary.json
```

This command fails if an old rank, healthy activation object, case, or run key changed. It also checks the full dataset against the manifest. The report adds intervals that resample whole fault families. That analysis retains the original point estimates and records its post hoc scope.
