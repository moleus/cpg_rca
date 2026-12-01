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

## Observed results

The all-deployment [source build](https://github.com/moleus/cpg_rca/actions/runs/46637117629) produced CPGs for 11 deployments. The upstream builder emitted FLOW/FSM for ten of them, with 256 entrypoints and 282 templates. The deployment manifest also references redis-cart, whose application source is absent here. Cartservice yielded 2,500 CPG nodes but zero entrypoints. Loadgenerator yielded two entrypoints and zero templates. The rank step initially lacked Graphviz. After installing it, the [completed paired run](https://github.com/moleus/cpg_rca/actions/runs/46638278668) reused the same graph artifacts.

| Strict measure on RE3-OB | Logs | Logs + generated graphs | Gained / lost |
|---|---:|---:|---:|
| Top 1 | 18/30 | 25/30 | 7 / 0 |
| Top 3 | 27/30 | 30/30 | 3 / 0 |

All seven Top-1 gains come from three service/fault combinations. All three Top-3 gains come from emailservice F4. The per-case sign test gives two-sided p=0.015625 for Top-1. Flipping all repetitions from the same service/fault combination together gives p=0.25 for Top-1 and p=1 for Top-3. Transfer to a new application remains unmeasured.

RetryService reproduced 86/86 upstream decisions on a newly generated graph. It accepted 40/40 valid train, 40/40 valid test and 1/6 invalid traces. Twelve upstream regression tests passed.
