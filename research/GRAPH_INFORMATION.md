# What a code graph can add to RCA

Research review: 2026-12-11. This note separates observed results from proposed methods. It does not report a new OpenSearch reproduction or a new accuracy result.

## Decision

Test a small graph of control, value, exception, and callback dependencies. Use it to explain a symptom and bound the code that can cause it. A service call graph alone does not express these constraints.

The first development cases are OpenSearch [#21304](https://github.com/opensearch-project/OpenSearch/issues/21304) and [#20550](https://github.com/opensearch-project/OpenSearch/issues/20550). The first tests a missing callback. The second tests a retry that cannot reach the action needed to clear stale state. Their fixes and tests were inspected. Neither case was run in this review.

Six case cards, with exact buggy and fixed commits, are in [the manifest](cases/opensearch-graph-obligations-2026-12-11.json). These are known development cases. They are not an untouched evaluation set.

## What the night experiments establish

The reviewed adjacent branch is `research/exp-lab-2026-12-11`, commit `087c1652b1f2ca4b7607194e1a42318216171a76`. This review does not modify that branch. The branch and its propagation probe are read-only references, not new publication targets for this loop.

### A local benefit exists, but it does not transfer to every suite

[E29](https://github.com/moleus/cpg_rca/actions/runs/48655993096) maps a log site to a possible outgoing call. On RE3-OB, Top-1 is 0.80, versus 0.50 for service names in log text. On RE2-OB, the values are 0.1389 and 0.1222. One wrong mapping gets 0.1444. On RE3-TT, the correct mapping and one wrong mapping both get 0.3333.

The TT extractor uses URL and log literals in the same method. It is not a Joern CPG. The OB extractor uses six FLOW anchors. One anchor maps an environment-platform message to cart and currency services. Reachability of those calls does not establish that they caused that message.

The missing strong control is log-to-source matching plus the surrounding method and its direct RPC calls. It uses the same source information without an interprocedural graph. A graph must improve on this control before its extra structure is credited.

### Propagation and arbitrary score spreading have different effects

[E30](https://github.com/moleus/cpg_rca/actions/runs/48737447243) was still running when the initial audit was made. The completed RE3 jobs contained the following unique first ranks. A tie is not counted as a unique first rank here.

| Suite | Cases / fault families | Log fusion without startup burst | Log novelty without startup burst | Static PageRank | Trace explain-away |
| --- | ---: | ---: | ---: | ---: | ---: |
| RE3-OB | 30 / 10 | 11 | 18 | 24 | 28 |
| RE3-TT | 30 / 8 | 6 | 18 | 0 | 21 |

Explain-away lowers the caller's suspicion when a suspect callee can explain the caller's symptoms. This is a more specific assumption than spreading an anomaly score over all neighbors. The result is a reason to test this mechanism. It is not evidence that every graph method works.

The explain-away arm uses a graph built from pre-incident spans. It therefore needs traces, even if its incident score uses logs. E30 has no matching static-only explain-away arm. Its windows are 300 seconds before injection and 180 seconds after it. Its published summary gives partial credit to ties. Do not compare its summary rates directly with the old 300/300-second, worst-tie workload experiment.

The completed RE2-OB job gives a weaker result. Its published Top-1 with partial tie credit is 0.0778 for log fusion, 0.1222 for static PageRank, and 0.1500 and 0.1444 for two wrong static mappings. Thus the strong RE3-OB result does not transfer to this suite.

In the saved OB graph, ad, cart, currency, and email services have no outgoing edge. These are the root service classes in RE3-OB. The graph also records a missing cart-to-Redis edge. A caller/leaf role prior is therefore a required control. Preserve in/out degree and node evidence in an additional edge randomization. A wrong node-identity mapping can change roles as well as exact neighbors.

The corpus has already informed method choices. All such comparisons remain exploratory. Selecting the best row from a large method sweep does not give a held-out result.

### A code region can help without a useful FSM score

The [fixed extraction report](https://github.com/moleus/cpg_rca/blob/087c1652b1f2ca4b7607194e1a42318216171a76/research/lab/results/2026-12-11/mutation/e21-shopflow-team-vs-fixed.md) tests one synthetic program. For its 283 log-visible main-cohort mutants, FLOW improves function Top-1 from 0.491 to 0.555 over the text-sequence baseline. Mean EXAM falls from 0.165 to 0.096. FSM adds zero to the same FLOW result. This supports a bounded source region more directly than FSM violation ranking.

The initial model accepted only 8 of 70 healthy requests. Fixed extraction accepts 70 of 70. This shows why graph validity must be checked before interpreting rejected paths as incidents.

There are 26 mutants with wrong output and unchanged original logs. [E27](https://github.com/moleus/cpg_rca/blob/087c1652b1f2ca4b7607194e1a42318216171a76/research/lab/results/2026-12-11/mutation/e27-shopflow-placement.md) makes none of these 26 visible with either CPG-greedy control-flow probe policy, even at 40 probes. This does not prove that no possible value probe can help. It shows a limit of the tested path probes.

The subjects have request IDs, sequential execution, and a graph from the healthy source. The mutants execute changed source. A healthy graph is an external reference. It is not the graph of the deployed faulty revision. The mutants share one small program and many locations. They are not 444 independent production bugs.

### Limits of the original workload experiment remain

The original 120 recordings contain 40 service/fault families with three repeats each. They do not represent 120 independent bug mechanisms. The recognized trace/span correlation in the log channel is zero. CPG sequences are `NOT_EVALUABLE` for every recording. This is an unavailable channel, not a valid negative result for all code analysis.

RPC adds trace observations. It did not consistently beat controls that use the same spans but remove caller identity. Recorded traffic replay has not tested live traffic, resource contention, or saturation. The complete results remain in [EXPERIMENT_LOOP.md](EXPERIMENT_LOOP.md).

## The information argument

Let S be source code, L the observations, and G a deterministic graph extracted from S. G adds no new measurements beyond S and L. It makes selected source constraints available to an algorithm. Thus a source-aware baseline is required.

Two runtime explanations that remain compatible with the same observations and source constraints cannot be uniquely separated by changing the ranking formula. The output must retain both explanations, abstain, or request a new observation.

Use the graph to construct and test explanations. Anchor observed messages and exception values. Follow the relevant value writers, guards, error propagation, and completion contracts. Reject an explanation only when it conflicts with established evidence. Keep unknown dynamic targets, missing input values, and external causes as unknown candidates. Report the supported code region and unresolved alternatives. Graph distance or an anomaly score alone cannot replace this check.

A CFG describes possible execution of the current code. A code bug can follow a fully valid path in that CFG. To call the path wrong, the analysis also needs an API contract, a value invariant, a known reference, or a confirmed incorrect result. Future fix code must not supply that contract to a blind ranker.

Separate these questions:

1. Is there an incident?
2. Which operation or object failed to make progress?
3. Which code region can produce that symptom?
4. Which defect or environment condition caused that region to behave this way?

Service Top-1 addresses only a small part of this chain. A smaller source region can still be useful when the exact root cause is not identifiable.

## Graph relations worth testing

| Relation | Additional inference | Evidence needed |
| --- | --- | --- |
| Control dependence and path predicates | A log constrains the branch that reached it | Matching deployed source, enabled log site, relevant values |
| Data dependence and aliasing | A logged wrong value points to its writers and inputs | Values or identities in logs; conservative handling of unknown aliases |
| Exception propagation | Separate the origin from wrappers and reporting sites | Exception types, cause chain, catch and rethrow edges |
| Callback registration and completion | Find a path that consumes work but does not complete or transfer it | API completion contract, listener identity or an explicit unknown |
| Object lifetime and resource ownership | Find use after close, a missing release, or stale retained state | Object generation, ownership rules, create/use/close relations |
| Protocol and retry transitions | Find a cycle with no progress or a missing trigger | State version, guards, retry conditions, terminal states |
| Lock acquisition and waiting | Find a possible lock-order cycle | Static lock scope; runtime waits to establish an actual deadlock |

A call edge is usually a may-call relation. It is not a must-call relation. A short graph distance, a large degree, or reachability alone does not establish cause.

Service edges can help when one callee failure explains symptoms in several callers. The reverse explanation must remain possible: a caller may send invalid data that makes a healthy callee reject the request. Link a reported error to the actual return value or exception of a call. Do not assign every nearby log to every reachable dependency. Test caller faults and shared-dependency faults, not only faults in leaf services.

For OpenSearch, useful units are often a shard operation, repository instance, replication attempt, allocation, or listener. A graph with one node per service discards much of this information. Preserve an index UUID and an allocation or primary term when they are actually observed. A shard number alone can combine unrelated indexes. A thread ID does not follow an asynchronous operation to its next thread.

## A testable use of control dependence without trace IDs

The saved [OB log anchors](https://github.com/moleus/cpg_rca/blob/087c1652b1f2ca4b7607194e1a42318216171a76/research/lab/graphdata/ob_log_anchors.json) link two checkout messages to `EmailServiceClient.SendOrderConfirmation`:

- `failed to send order confirmation to`: the `err != nil` branch.
- `order confirmation email sent to`: the opposite branch.

The same pair is present in [upstream checkout source](https://github.com/GoogleCloudPlatform/microservices-demo/blob/cd7185dbb0818991ba8ec452d1770a85e8ad4c9b/src/checkoutservice/main.go#L273-L277), SHA `cd7185dbb0818991ba8ec452d1770a85e8ad4c9b`. Failure uses WARN and success uses INFO. This upstream SHA is not established as the deployed dataset revision. Source agreement with the saved anchors does not replace that provenance check.

This suggests a count of completed attempts: `failure / (success + failure)`. The graph contributes the relation that these sites are alternative outcomes of one call. It does not contribute a new log event. This can separate more requests from a larger failure fraction without ordering all requests or assigning trace IDs.

Before a test, verify that both outcomes are logged in the deployed revision, at captured levels, exactly once per completed attempt. Check early exits, retries, and message loss. WARN and INFO can have different delivery probabilities. The measured ratio is an observed completion-error fraction until this bias is checked. A call that never completes contributes to neither outcome. Its progress needs a separate start/completion obligation. Request-mix changes can also change the failure fraction; stratify only by observed operation fields, not fault labels.

This is a candidate mechanism, not a measured improvement. Compare it with the same outcome grouping from the local method source. This control determines whether interprocedural graph extraction adds value. A pair with no observed events has no usable denominator and must remain unavailable.

A [read-only coverage audit](results/email-pair-coverage-2026-12-11.json) checked all 120 input files at RCAEval revision `8b6c06a7a15bcecdbf70b611a13b789c5925dc17`. It read no fault-label columns and computed no ranks. Case IDs contain label strings; the audit retains them as identifiers but does not parse them. All files were read successfully. A second offline execution reproduced all counts and file hashes.

| Suite | Cases | Healthy success / failure, 300 s | Incident success / failure, 300 s | Incident windows with a denominator | Incident windows with a failure |
| --- | ---: | ---: | ---: | ---: | ---: |
| RE2-OB | 90 | 12,519 / 0 | 11,455 / 16 | 90/90 | 3/90 |
| RE3-OB | 30 | 1,712 / 0 | 663 / 833 | 29/30 | 15/30 |

These are event counts and signal availability, not diagnostic accuracy. One RE3 window has neither outcome and must remain unknown. RE2 has little failure evidence. Neither suite has this failure template in the healthy or donor windows. Template novelty is therefore a required strong control before any ratio gain is credited. The source-to-deployment and WARN/INFO delivery limits above still apply.

Run the audit with Python and `pyarrow==21.0.0`:

```bash
python research/audit_email_pair.py --cache /path/to/rcaeval-cache --output /path/to/email-pair-coverage.json
```

Add `--offline` to use an existing cache. The script checks the pinned manifest checksum and records every input hash. It does not launch a workload or fit an RCA method.


## Represent missing observations explicitly

Store the observation state separately from the program state:

| State | Meaning |
| --- | --- |
| OBSERVED | A record matched this log site |
| EXPECTED_ABSENT | The obligation, observation coverage, and time bound are established, but the record is absent |
| NOT_OBSERVABLE | The level is disabled, the site does not exist in this version, or capture is unavailable |
| UNKNOWN | Entry, guard, correlation, collection, or completion time is not established |

An expected event needs all of the following: an observed entry into the relevant operation; a justified obligation under its actual guards; an enabled log site; known collection coverage; and a completed observation interval. Retain crash, cancellation, retry, and exceptional exits. A post-dominator on normal terminating paths is not a liveness guarantee.

Missing records can come from an unexecuted path, suppressed emission, or lost delivery. These explanations must not be collapsed into one zero counter. Match the logging configuration and source revision to the incident.

When coverage is incomplete, absence may remain a statistical signal if its reliability is measured on separate healthy data. It is not a valid hard exclusion. Report that weaker status and the cost in healthy errors. Do not estimate reliability from the incident labels being ranked.

Without IDs, use one-event constraints or aggregate conservation where justified. For an operation counted once at entry and once at a terminal outcome:

`starts - terminal_outcomes = inflight(end) - inflight(start)`

The equation needs complete counters and correct treatment of retries and cancellation. An open operation at the window boundary is not a fault. Do not invent a request sequence from file row order or close timestamps.

## Two concrete OpenSearch mechanisms

### Missing callback: #21304 / #21305

The buggy parent is `ed78e79c15d2ad013687407b9d0391fc1b1f4b1d`. [The fix](https://github.com/opensearch-project/OpenSearch/commit/f58c90c7a207672f2b8d2119b462cff80599ec20) adds a listener response in the `PrimaryShardClosedException` branch of `TransportWriteAction.failShardIfNeeded`.

The caller supplies callbacks that decrement pending work or terminate the operation. The old branch returns without either callback. This is a missing completion obligation, even though its path is legal in the old CFG. The old test expected zero callbacks; the fixed test expects one. A green old test therefore does not validate the contract.

The issue has TRACE-level logs and task state. TRACE is a log level, not distributed tracing. It still supplies extra evidence beyond INFO. The task excerpt and TRACE excerpt have different request sizes and times. They cannot be treated as the same request. The relevant WARN is suppressed for this exception class.

A callback checker may find this defect with source alone. Include a code-only baseline. The logs must demonstrate a further narrowing of relevant obligations before claiming an RCA benefit.

### Stale checkpoint retry: #20550 / #20551

The buggy parent is `985b0c8cbb0832cf85438cc39317c555c00c9e3c`. [The fix](https://github.com/opensearch-project/OpenSearch/commit/09b6a36ea98862ea7c13d530f619835d43d3c087) carries an `isRetry` flag and exempts retries from the stale-checkpoint rejection.

Production ERROR excerpts show a remote circuit-breaker failure and later stale-checkpoint failures. The old code retains a handler on the primary by allocation ID. A retry can reuse its old checkpoint. The replica rejects that checkpoint before the file-transfer path that can clear the retained state. The useful relation is between the guard and state cleanup across the protocol.

The exception chain already identifies several methods. The proposed graph must add evidence beyond that chain and the surrounding source. The regression test adds logs inside fault-injection hooks. Those messages must be excluded from a production-log input. The public issue contains excerpts, not a full ordered capture.

## Other cases and negative controls

| Issue | Mechanism | Required distinction |
| --- | --- | --- |
| [#17531](https://github.com/opensearch-project/OpenSearch/issues/17531) | A snapshot keeps using a closed repository object and repeats a state update | Old and new repository instances share a name; a missing start log does not prove request entry |
| [#18314](https://github.com/opensearch-project/OpenSearch/issues/18314) | Snapshot deletion waits for an unfinished future | Old WARN logs do not identify why the future failed to finish; added DEBUG logs are extra input |
| [#11869](https://github.com/opensearch-project/OpenSearch/issues/11869) | Index close and failover acquire locks in conflicting order | The issue uses thread dumps; static potential cycles are not proof of a runtime deadlock |
| [#17595](https://github.com/opensearch-project/OpenSearch/issues/17595) | Failed checkpoint publication has no new write to trigger progress | A missing trigger needs observed checkpoint creation; the fix has a finite retry timeout |

Do not treat every fix location as the sole physical cause. A patch can add a timeout or improve diagnostics without proving why an external future stopped. The case manifest records that distinction.

## Existing research and datasets

[SherLog, ASPLOS 2010](https://www.eecg.toronto.edu/~yuan/papers/asplos10-sherlog.pdf) infers must/may paths and value constraints from source and logs. Its prototype does not connect paths across threads and message-passing processes. This is a direct predecessor, not a new idea created by using CPG storage.

[LogEnhancer](https://www.eecg.toronto.edu/~yuan/papers/logenhancer-tocs.pdf) uses program analysis to choose values that reduce ambiguity in logs. It changes observability. This motivates a second mode: select a small additional observation when the existing evidence cannot distinguish candidates.

[Negative provenance, SIGCOMM 2014](https://haeberlen.cis.upenn.edu/papers/negative-provenance-sigcomm2014.pdf) explains missing events from conditions and causal records. It does not recover arbitrary missing execution evidence from sparse application logs.

[Panorama, OSDI 2018](https://www.usenix.org/conference/osdi18/presentation/huang) uses caller observations to detect failures that a component does not report. It adds observation mechanisms. Its result must not be described as analysis of unchanged logs alone.

| Source | Use here | Limit |
| --- | --- | --- |
| [OpenSearch issues and tests](https://github.com/opensearch-project/OpenSearch) | Domain cases with patches and regression tests | Must collect full native logs and reproduce each selected pair |
| [Errlog reports](https://opera.ucsd.edu/software-released/errlog) | More than 150 documented real failures, propagation mechanisms, some reproduction instructions | Old versions; not all cases were reproduced; not a ready container benchmark |
| [Bugs.jar](https://github.com/bugs-dot-jar/bugs-dot-jar) | Java buggy revisions, reports, patches, and test results | Application logs and incident workloads are not guaranteed |
| [Defects4J](https://github.com/rjust/defects4j) | Controlled real defects with triggering tests | Test failures do not necessarily have useful production logs |
| [BugSwarm](https://www.bugswarm.org/docs/dataset/database-organization/) | Reproducible fail/pass builds, logs, SHA, and reproducibility metadata | Filter build, configuration, and flaky failures; CI logs are not service telemetry |
| [RCAEval](https://huggingface.co/datasets/phamquiluan/RCAEval) | Service ranking and recorded workload controls | Service/fault labels do not identify a source defect; repeated injections share mechanisms |
| [Loghub HDFS](https://github.com/logpai/loghub/blob/master/HDFS/README.md) | Object grouping by block ID, parsing, missing-event robustness | Normal/anomaly labels are not root-cause method or fix labels |

## Next hypothesis and admission gate

H4-source, specified before a new implementation or replay: given the same native logs, exception chain, and deployed faulty source, typed control/data/callback relations reduce the source region that must be inspected to reach an independently confirmed defect, compared with template-to-source plus the surrounding method and direct calls. Abstention must not shrink the original candidate set. Measure cause retention and report causes outside the graph or candidate scope. The method must not infer non-execution from disabled or incomplete logs.

The six reviewed cases are development material. Use #21304 to test extraction of completion obligations. Use #20550 to test whether native ERROR logs help explain a persistent retry. Use the other four to test limits. Before an accuracy study, reserve new bugs by family and project. A rerun of an inspected issue is not blind validation.

Admission steps:

1. Run the exact regression test on the fixed commit and on its parent with the same test. Copy only test changes to the parent. A compile or setup failure is not a reproduced bug. If the test depends on a new API, prepare a compatible harness and preserve its diff without moving the production fix to the parent. Confirm the expected failure mechanism. Record build, configuration, source and binary hashes.
2. Capture native production logs at INFO/WARN/ERROR. Keep test runner output and injection-hook messages outside the diagnosis input. Record the event fields, matched-site fraction, uniquely correlated fraction, enabled-site fraction, and collection loss if known.
3. Build the graph from the faulty deployed source. Check reachable healthy paths and exception/callback edges. Treat unresolved dynamic targets as unknown. Do not use the fix, issue explanation, test name, or assertion text in ranking.
4. Freeze candidate scope, tie policy, and rules before ranking. Compare text/template, exception-chain plus local source, code-only obligations, interprocedural graph, no-edge, and typed wrong-edge controls. Preserve node attributes and evidence across graph controls. Record what each shuffle preserves. For service propagation, add a degree/leaf-role prior and degree-preserving edge controls. Report how many edges changed and how many distinct randomized graphs were possible; small graphs can yield repeated or unchanged controls.
5. Add separate evidence tiers only after the native-log result: existing DEBUG/TRACE logs; one task/thread snapshot; then a chosen value or completion probe. Give the same new evidence to all applicable baselines. Measure runtime overhead separately.
6. Report all cases, including no-signal failures. Report function Top-k, pessimistic ties, inspection effort, retained-cause coverage, wrong exclusions, abstention, healthy errors, time, and memory. Count bug mechanisms as units; do not inflate n with workload seeds or repeats.
7. Test healthy request-mix changes, bursts, cancellation, and slow valid completion. A live workload test is a separate stage. Preserve the existing replay baseline and seeds.

No new ranker or CI job was created for this review. The only new data pass was the local read-only signal coverage audit. It is not an accuracy experiment. The healthy-calibration question in the earlier loop remains useful for alarm gating. It cannot supply an empty CPG channel with new evidence. The immediate priority is to establish a valid observable mechanism on a real defect.
