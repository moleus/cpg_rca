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

Completed: [run 48632676891](https://github.com/moleus/cpg_rca/actions/runs/48632676891), commit `2d1cc3c29fc45b4445ce28b25e7a26adb274c4fd`. Both dataset jobs passed. The experiment is in [PR #16](https://github.com/moleus/cpg_rca/pull/16).

Twenty-three focused tests and the experiment self-test passed locally and in both CI jobs. Artifact ZIP checksums matched GitHub:

| Artifact | ID | SHA-256 |
| --- | ---: | --- |
| workload-RE3-OB | 16450561058 | `d15aa5b3769631770c782690dfe71d05e0e20549994e5a5ca864cff7c891e6b7` |
| workload-RE2-OB | 16449806605 | `292686ddbae3ecf1eb02fdde7b28534027a2ff75a2520077beb3f2be0447124e` |

### Exact comparison with the old run

The audit compared all seven old methods in every case and scenario. It checked case IDs, run keys, labels, ranks, and healthy activation objects.

| Suite | Cases | Scenario/seed rows | Exact legacy values |
| --- | ---: | ---: | ---: |
| RE3-OB | 30 | 1,830 | 12,810 |
| RE2-OB | 90 | 5,490 | 38,430 |
| Total | 120 | 7,320 | 51,240 |

There were zero mismatches. The total contains 38,640 rank values and 12,600 healthy activation objects.

### Top-1 results

Every method includes the same log baseline. The count controls use the same observed cross-service spans as the graph methods.

| Suite | Scenario | Logs | Incoming counts | Incoming shares | RPC graph | Conditional RPC shares |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| RE3-OB | Original windows | 60.00% | 63.33% | 60.00% | 63.33% | 60.00% |
| RE3-OB | Random mix, 20 blocks | 59.33% | 57.33% | 58.00% | 57.33% | 58.67% |
| RE3-OB | Burst, 20 blocks | 60.00% | 36.67% | 46.67% | 47.33% | 46.67% |
| RE2-OB | Original windows | 13.33% | 25.56% | 30.00% | 21.11% | 22.22% |
| RE2-OB | Random mix, 20 blocks | 6.89% | 21.33% | 22.22% | 18.89% | 18.67% |
| RE2-OB | Burst, 20 blocks | 1.11% | 20.00% | 21.11% | 21.78% | 22.00% |

Twenty blocks means 20 sampled 30-second blocks. It does not mean 20 times the request rate. Added counts and ratios are in each artifact row. Workload seeds are averaged within each incident.

### Decisions from this run

H1 did not show a consistent benefit from links over the same trace data without links. On original RE3 windows, graph and incoming counts have equal Top-1 and Top-3. Their ranks agree in 29 of 30 cases. On original RE2 windows, incoming counts find 23 targets first; the graph finds 19.

The graph helps against raw incoming counts during the RE3 burst. It still loses to logs alone there. RE2 burst MRR is almost equal for graph and counts: 0.44211 versus 0.44344. Counts have higher Top-3: 60% versus 46%.

H2 did not yield a general improvement. Conditional RPC shares reach 22.22% Top-1 on original RE2 windows, but only 60% on RE3. Incoming shares without caller links reach 30% on RE2. Keep these as measured candidate methods. Do not select a deployment rule from these test labels.

H3 depends on the suite. On original RE3 windows, 8 of 20 wrong target mappings match or exceed graph Top-1. On RE2, one matches Top-1 and none reaches graph MRR. This supports correct service identity in RE2. It does not show that links beat endpoint counts.

### Repeated faults and uncertainty

After the run, the audit used `cases.parquet` to group cases by dataset, root-cause service, and fault. This is post hoc descriptive analysis. It does not change any score.

RE3 contains 10 fault families with three repeats each. RE2 contains 30 families with three repeats each. The new analysis resamples whole families and retains case weights.

| Comparison | Metric difference | 95% interval by family |
| --- | ---: | --- |
| RE3 original: graph minus counts | MRR -0.00167 | [-0.00500, 0.00000] |
| RE2 original: graph minus counts | MRR -0.04309 | [-0.09011, -0.00107] |
| RE3 burst: graph minus logs | Top-1 -12.67 percentage points | [-28.00, -1.33] points |
| RE2 burst: graph minus counts | MRR -0.00133 | [-0.02408, 0.02552] |

These intervals describe the sampled families. The study has one application and few service classes. It does not estimate accuracy on a new deployment.

### Evidence limits confirmed on the full cohort

All 120 log schemas contain only `timestamp`, `container_name`, and `message`. Timestamps use integer seconds. The parser recognized zero trace/span correlations in both clean and donor windows. All CPG sequence arms remain `NOT_EVALUABLE`.

In the original two windows, RE3 has 874,628 log records and RE2 has 6,332,311. Same-service timestamp ties contain 866,793 and 6,312,661 records respectively. Row order cannot supply missing request order.

Healthy-only rankings are nonempty in every 20-block replay. This remains an activation measure, not false-positive rate. Live service load and saturation were not tested.

### Stored evidence

[The compact result](results/workload-controls-2026-12-10.json) contains all scenario point estimates, selected paired intervals, coverage totals, input hashes, and the parity audit. Full per-case results remain in the two workflow artifacts.

`research/summarize_workload_controls.py` reproduces the exact comparison and family analysis from the old artifact, new artifact, and pinned case manifest. Manual checks verify unequal family sizes and rejection of changed ranks, healthy scores, run keys, and case IDs.

## Next iteration: calibrate evidence on healthy traffic

The next question is whether small normal changes receive too much weight from rank fusion. A positive channel receives a rank vote even when its absolute change is small.

This corpus has already informed method choices. A further test on it is exploratory, even with separate healthy calibration windows. Untouched validation needs reserved or new recordings.

1. Define the calibration split before scoring the next candidate. Use different recordings for calibration and evaluation. Keep related fault repeats together for reporting.
2. Verify trace identity, time ranges, and input hashes. The manifest shows no overlap between the 600-second pre-injection intervals within either suite. Time separation alone does not prove independence.
3. Use only pre-injection observations to set one fixed evidence threshold for each method. Apply the same rule to the graph and no-link controls.
4. Evaluate both fault ranking and abstention on held-out healthy traffic, changed mix, and bursts. Average repeated seeds within a case. Report intervals by fault family.
5. Keep the current ungated methods. Report the cost in missed faults as well as reduced healthy activation. Do not fit thresholds to fault labels.

The CPG study needs separate input with trace ID, span ID, precise event order, and the matching source revision. Do not replace missing order with file order or call that a CPG result.

The monitor remains active. It should read this completed result before it starts a new test. It should act on the calibration question above, not rerun this finished comparison without a change.

## Research review: new user direction on 2026-12-11

The user asks which code relations can provide useful evidence with sparse metrics and logs, including missing events. The user also asks to read the other agent's night experiments. This updates the immediate research priority. It does not authorize edits to the other agent's branches, master, or PR #13.

The workload branch remains at scoring result commit `808dd58e1c72cf7362de3832e31b4b41caceae99` before this documentation change. There is no executed iteration 2 calibration test. The next-calibration section above is a proposed test, not a result.

The earlier trace/span ID requirement applies to the per-request sequence arm. It does not rule out source constraints from one event, values, exception chains, object keys, or aggregated alternative outcomes. These require their own observation checks.

### Read-only adjacent experiments

- Lab branch: `research/exp-lab-2026-12-11`, SHA `087c1652b1f2ca4b7607194e1a42318216171a76`.
- [Current lab run 48737447243](https://github.com/moleus/cpg_rca/actions/runs/48737447243). At 07:42 UTC, only its E30 RE2-TT job remained active. No job was cancelled or duplicated.
- [Earlier log-anchor run 48655993096](https://github.com/moleus/cpg_rca/actions/runs/48655993096).
- [Earlier fixed-extraction mutation run 48658643942](https://github.com/moleus/cpg_rca/actions/runs/48658643942).
- Propagation archive branch: `research/exp-propagation-bench-2026-12-11`, SHA `5aa34e919242aabe6f75a3eb42a68779af766b6d`, [run 48737586918](https://github.com/moleus/cpg_rca/actions/runs/48737586918). This is an archive inspection, not RCA evaluation. Its listing job was active at 07:42 UTC.

These are read-only research references. They are not publication targets for this loop. Continue to observe the active runs without a duplicate. Do not select a winning parameter from the completed test labels.

### New evidence and limits

E29 log-to-call anchors score 0.80 Top-1 on RE3-OB versus 0.50 for service names in log text. On RE2-OB the values are 0.1389 and 0.1222; one wrong mapping scores 0.1444. A source-aware local-method control is still needed.

Completed E30 RE3 jobs show that the scoring assumption matters. Static PageRank gives 24/30 unique first ranks on OB and 0/30 on TT. A log-novelty control gives 18/30 on each. Trace-based explain-away gives 28/30 and 21/30. It uses pre-incident spans, so this is not a zero-trace result. E30 windows and tie policy differ from this branch's workload study.

In completed E30 RE2-OB, Top-1 with partial tie credit is 7.78% for log fusion, 12.22% for static PageRank, and 15.00% and 14.44% for two wrong static mappings. A broad claim of graph improvement is still unsupported. All four root service classes in RE3-OB are leaves in the saved OB graph, which omits cart-to-Redis. Add a caller/leaf-role prior and degree-preserving edge controls before crediting exact topology.

The fixed E21 FLOW model improves function Top-1 from 0.491 to 0.555 on 283 log-visible mutants. Its FSM gives no further improvement. These are synthetic mutations of one program with request IDs and a healthy reference graph. Twenty-six mutations change the output but not the original logs. The tested CPG-greedy path probes in E27 make none of these 26 visible, even at 40 probes.

The original workload comparison still has zero recognized trace/span correlations in logs and zero evaluable CPG sequence cases. Its 120 recordings contain 40 service/fault families. Neither this review nor the earlier replay measures live traffic or saturation.

The compact [read-only audit](results/graph-information-audit-2026-12-11.json) records metrics, source SHAs, run IDs and verified artifact ZIP digests. The detailed analysis is [GRAPH_INFORMATION.md](GRAPH_INFORMATION.md).

### Verified error in the archive probe

[Probe job 149821695232](https://github.com/moleus/cpg_rca/actions/runs/48737586918/job/149821695232) is green but ends with `io.UnsupportedOperation: seek` at `resp.fp.tell()`. Its command pipes Python through `head` and `tee` under `bash -e`, without `pipefail`. Thus the shell masks the Python failure. Some schemas were printed; final archive totals were not. Do not count this as a completed dataset validation. Do not fix the other branch from this loop.

### Decision and preregistered next question

H4-source: with the same native logs, exception chain and deployed faulty source, typed control/data/callback relations reduce source inspection effort relative to template matching plus the surrounding method and direct calls. Missing disabled or uncollected logs must produce unknown evidence, not proof of an unexecuted path.

Use the six [OpenSearch case cards](cases/opensearch-graph-obligations-2026-12-11.json) as development cases. Issue #21304 tests a missing callback obligation. Issue #20550 tests stale state that prevents retry progress. The other cases test object lifetime, incomplete futures, lock order and missing retry triggers. Their issue/fix/test sources were checked. No local or CI reproductions of these six cases were run in this review.

Before a new accuracy run, pass the reproduction and observation gates in GRAPH_INFORMATION.md. Build from the deployed faulty revision. Exclude fix text, issue explanations, test names, and injection-hook logs from ranking input. Include code-only, local-source, no-edge, and typed wrong-edge controls. Preserve failures and unknown cases. Reserve new bugs for validation; these inspected cases are not a blind test set.

This update adds documentation, evidence, and a read-only signal coverage audit. No ranking code, weights, original inputs, seeds or workflows change. No new run is justified by a documentation change. Healthy-only calibration remains a separate alarm question. It cannot create missing CPG evidence. The immediate next step is a reproducible native-log observation check for a real callback or retry defect. A second candidate is the checkout email success/failure pair: control dependence could define a failure fraction without trace IDs. Check its native-log coverage before running a new ranking experiment. Compare it with grouping derived from the same local source.

The existing hourly monitor was paused when checked. It was resumed under the user's instruction to continue watching. Its scope and schedule were preserved. No second monitor was created. It must read this updated decision before any further experiment.

### Outcome-pair availability gate

The local audit read all 120 pinned RCAEval log files, without ranking or fault-label columns. Case identifiers contain label strings; these were not parsed or used. Every input hash and count is stored in [email-pair-coverage-2026-12-11.json](results/email-pair-coverage-2026-12-11.json). The script is [audit_email_pair.py](audit_email_pair.py). A second offline execution matched all per-case counts and hashes. Zero data-read errors occurred. The pinned manifest checksum is checked before use.

For 300-second incident windows, RE2-OB has 11,455 success records and 16 failure records; 90/90 windows have a denominator, and 3/90 contain a failure. RE3-OB has 663 success records and 833 failure records; 29/30 have a denominator, and 15/30 contain a failure. Both healthy and donor windows have zero records of this failure template. Therefore the next comparison must include template novelty and the local-source grouping control. These counts do not measure RCA accuracy.

The matched upstream source is `cd7185dbb0818991ba8ec452d1770a85e8ad4c9b`, not a confirmed deployed dataset SHA. Failure is WARN and success is INFO; unequal delivery can bias the observed fraction. A hanging call can produce neither event. Preserve these limits and the one empty denominator.

At 07:51:12 UTC, archive run 48737586918 ended with `cancelled`. This review did not cancel it. The actor is not established. Do not restart this read-only reference branch from this loop. Lab run 48737447243 was still active at the next check.
