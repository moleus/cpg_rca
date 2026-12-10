# RCA graph experiment loop

## Task

Use the graph's links as evidence. Compare these methods on the same incidents:

- Changes in logs only.
- Changes in observed calls between services.
- Changes in log sequences that code graph edges support.
- Both graph signals together.
- The same data with no links, and with wrong links.

Repeat the comparison with extra healthy traffic, changed request mix, a traffic burst, and healthy data only. Wait for each run. Read its results. Fix a measured problem and run the next test. Keep adverse results.

The user permits changes to the experiment branches and GitHub Actions runs. The active branch is `research/workload-noise-ablation`. The earlier graph branch is `research/edge-transition-ablation`. Do not change `master` or the separate aggregation experiment in PR #13.

## Iteration 0: checked results

The two starting runs completed with `success`:

- [Edge and transition run 48619474896](https://github.com/moleus/cpg_rca/actions/runs/48619474896), commit `79371704f0037272e2c5a8677299bdf50ef1e417`.
- [Workload run 48619962519](https://github.com/moleus/cpg_rca/actions/runs/48619962519), commit `9dd217941d3f04e68b0e4c6d9247f985c9cc9950`.

The artifact ZIP digests match the digests returned by GitHub:

| Artifact | SHA-256 |
| --- | --- |
| edge-RE3-OB | `7cdf0f56a304e0546c6d85b6d79dfb49d718ef6b737b129e446b00297a1a6eea` |
| edge-RE2-OB | `fa7e51b954ea4e0c898559a2fccd88f55a8c26703fd17f3e56c49647ea687ddd` |
| workload-RE3-OB | `08128548d3c9a7ffc61d36a02cd397c4581c22066592383a477059e34cfe3359` |
| workload-RE2-OB | `f8ff0fba69111fa997bf7f6371f4a480505b4b02d5f891a2e9145b8815f6c1b0` |

### Original windows

Top-1 uses the worst rank in a tie. Missing targets score zero.

| Suite | Incidents | Logs Top-1 | Logs + RPC Top-1 | Logs MRR | Logs + RPC MRR |
| --- | ---: | ---: | ---: | ---: | ---: |
| RE3-OB | 30 | 18/30 | 19/30 | 0.75556 | 0.80111 |
| RE2-OB | 90 | 12/90 | 19/90 | 0.30978 | 0.42908 |

### Added healthy traffic: 20 sampled blocks

Each block covers 30 seconds. Twenty blocks do not imply an equal number of requests in each case. Metrics first average the five workload seeds within each incident.

| Suite | Scenario | Logs Top-1 | Logs + RPC Top-1 |
| --- | --- | ---: | ---: |
| RE3-OB | Random request mix | 59.33% | 57.33% |
| RE3-OB | Incident burst | 60.00% | 47.33% |
| RE2-OB | Random request mix | 6.89% | 18.89% |
| RE2-OB | Incident burst | 1.11% | 21.78% |

### Limits found

1. The parser recognized zero correlated logs in all 120 cases. Thus the CPG sequence channel was empty. `combined` was equal to `rpc`. This does not measure the effect of valid CPG sequences.
2. Logs versus RPC adds trace data as well as graph links. The old comparison cannot isolate those two effects.
3. One cyclic change of target names is a weak control. It does not show the distribution over wrong target assignments.
4. The RPC score uses raw count changes. Its result can change when workload volume changes.
5. A nonempty ranking on healthy data is not a measured false alarm. The ranker has no calibrated incident threshold. Healthy-only activation reached 100% at 20 blocks.
6. This is replay of recorded telemetry. The experiment does not send new requests to running services. It cannot measure saturation caused by added traffic.

## Iteration 1: protocol recorded before the next run

This is an exploratory test on the existing corpus. It is not a held-out test of generalization.

### Hypotheses

H1: Caller-to-target links add information beyond endpoint counts from the same spans. Compare the old RPC channel with an incoming-count channel that drops caller identity. Use one extra rank-fusion channel for each method.

H2: Conditional target shares reduce sensitivity to uniform scaling of a caller's traffic. Test a new channel based on changes in those shares. Compare it with incoming shares without caller-to-target links. Fix the formula before execution. Do not select weights from fault labels.

H3: Correct target identities score better than 20 fixed wrong target assignments. Apply the same target mapping to both windows and to all scenarios. The mappings do not use fault labels. This control preserves caller degrees and the target-degree multiset. It does not preserve each named target's degree.

### Fixed inputs and reporting

- Keep both datasets, all 120 incidents, 300-second windows, workload seeds 0 through 4, and levels 3, 10, and 20.
- Keep the seven original methods and their rank calculations. Verify their per-case outputs against iteration 0.
- Keep the data revision and source-graph archive hash from iteration 0.
- Report actual added log and edge counts. Report the ratio to each original window where the denominator is nonzero.
- Mark an absent sequence signal as `NOT_EVALUABLE`. Report parser/schema coverage. Do not infer request order from file row order.
- Report paired Top-1, Top-3, and MRR differences. Average workload seeds within each incident before computing confidence intervals.
- Bootstrap incidents. Do not count workload or permutation seeds as independent incidents. These intervals describe this corpus; repeated faults and one application limit their scope.
- Keep healthy ranking activation separate from false-positive rate. A detection study needs a frozen threshold and independent healthy calibration data.
- For a conditional edge score, a caller with zero observed outgoing calls in either window has an undefined distribution. Report this limit. Do not treat missing telemetry as a valid zero-exposure estimate.
- Keep the original RPC channel even if the new candidate is worse. A successful CI job does not prove a useful ranking change.

### Completion gate

Read both dataset reports after the new commit completes. Verify cohort sizes, original-method equality, sequence availability, and paired control results. Record the run, commit, artifact digests, measured result, and next justified action below. Do not create a new run for a documentation-only update.

## Monitor

A recurring task checks this experiment each hour. It reads this file before it acts. Each iteration must have a concrete question and preserved evidence. Do not launch a duplicate while an earlier run is active. Do not cancel active runs. If there is no justified next change, record that limit and keep watching for new evidence.

## Iteration 1 result

Pending. The hypotheses above were written before the new experiment ran.
