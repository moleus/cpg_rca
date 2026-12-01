# Source-to-rank reproduction

The workflow inventories Deployments in the release manifest of Google Online Boutique at ce03d344011cb264b1916059f186865930b6f5ec, its last public commit before 2024-11-17 UTC. The first alert in RE3-OB was on 2024-11-18. The revision is a calendar-based source proxy. The dataset does not identify a matching deployed image digest. The experiment consumes recorded logs from injected testbed incidents.

For every deployment with matching sources, CI selects its Joern frontend from the source language, exports the whole-service CPG with Joern 4.0.478 and runs this checkout's builder.py with default traversal settings. Inspect the inventory and the status of each job for excluded deployments, build failures and missing outputs. Empty or failed models contribute zero graph evidence. Java provider discovery also reads its freshly exported DOT. The runtime has no access to the workload source checkout or evaluator labels in its command-line arguments. A separate RetryService control builds the fixture from source and compares each complete-trace decision against the project's published benchmark.

All 30 RE3-OB cases enter the denominator. The ranker reads an anonymous CSV with timestamp, service and message. For each case the evaluator makes two CLI calls with the same timestamp and observations. One receives an empty graph directory and one receives all successful builds. A tie counts as a Top-k success only when the entire group fits. The evaluator saves both candidate lists, log digests, graph evidence and paired gains/losses. The injection timestamp is supplied as the alert, so these results measure localization given the time. Repetitions within the same fault mechanism are related.

With a local copy of the incident Parquet data and output from builder.py:

```sh
python3 research/product-e2e/check.py benchmark data generated paired.json --cpg raw-java
python3 research/product-e2e/check.py retry services/retryservice/export.dot retry.json
python3 -m pytest -q tests/test_fsm_interprocedural.py
```

[Workload commit](https://github.com/GoogleCloudPlatform/microservices-demo/tree/ce03d344011cb264b1916059f186865930b6f5ec) · [Incident data](https://huggingface.co/datasets/phamquiluan/RCAEval/tree/8b6c06a7a15bcecdbf70b611a13b789c5925dc17) · [Joern release](https://github.com/joernio/joern/releases/tag/v4.0.478)
