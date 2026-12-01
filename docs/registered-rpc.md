# From a saved FLOW call to a ranked service

```sh
python3 -m eval.rca_artifact_rank build/output incident.json --limit 3
python3 -m eval.rca_artifact_rank build/output incident.json --limit 3 --require-fsm
```

Pass one deployment's artifact directory and two equal observation windows. Each service subdirectory holds its `trie.json`, `*.flow.json` and optional paired `*.fsm.json`. Its directory name is the service ID used in the observations. The input JSON has `before` and `after` arrays of `[service_id, message, count]`. The input contains no fault label.

The ranker reads generated Go and Python gRPC registration calls and Node grpc-js service definitions. A typed client call contributes a remote edge only if exactly one service contains the matching registered contract. Ordinary source strings, unsupported servers and shared contract names yield no edge. The match uses the unqualified contract name across language namespaces. Multiple deployments must be analyzed separately. A same-named unrelated interface can still match if its actual provider is missing from the export.

A new or increasing error can vote for a dependency when its template maps to a logger preceded by a reachable RPC in the existing bounded FLOW projection. The command combines that vote with error change, stack change and log volume change through RRF. Output includes the caller, RPC, static logger ID, branch evidence, provider registration method, line and node ID. A candidate can be proposed even when the target emits no logs. `--require-fsm` keeps a logger only if the corresponding entrypoint's saved FSM includes that log ID on a transition. This checks static membership; it does not match an observed sequence or establish causality.

## Online Boutique on 30 RE3 code-fault cases

254 saved Joern FLOW graphs, ten service log catalogs and 254 paired historical FSMs produced five uniquely registered contracts, eight directed caller/provider pairs and five logger sites with upstream RPC evidence. Five services registered Health, which the resolver left ambiguous. Four provider contracts recognized by the older directory-name heuristic lack supported registrations in this export.

| Evidence, at the annotated fault time | Unique first | Guaranteed top 3 | Guaranteed top 5 |
| --- | ---: | ---: | ---: |
| Logs only | 18/30 | 27/30 | 29/30 |
| All registered dependencies + logs | 24/30 | 30/30 | 30/30 |
| Registered dependencies near matching log + logs | 22/30 | 30/30 | 30/30 |
| Same, paired FSM transition required | 22/30 | 30/30 | 30/30 |
| Earlier directory-name heuristic + logs | 25/30 | 30/30 | 30/30 |
| Other cases' label frequencies + logs | 25/30 | 30/30 | 30/30 |

All four additional first-place hits come from emailservice. The scoped graph issued a positive vote in only 15 incidents, all carrying that label. Redirecting every provider to another provider in all 44 derangements of the five observed targets gives 16–18 first places and 27 top-three hits. This tests whether correct provider identity matters on this particular sample. The log-only comparison and the strong frequency baseline limit what this study can establish about transfer to different systems.

CI downloads the checksum-pinned [source-derived graph archive](https://github.com/moleus/cpg_rca/tree/cee96f1f3a6cb989fa188e04f67d7c2a1dff14be/experiments/saved-flow) and the [pinned public incident data](https://huggingface.co/datasets/phamquiluan/RCAEval/tree/8b6c06a7a15bcecdbf70b611a13b789c5925dc17). The workflow reports all three window offsets, per-label outcomes and directional span support in downloadable JSON. The exact equivalence between the graph build and the benchmark containers is unknown. A linked parent/child span corroborates the service pair in that trace; it does not link an incident log line to that span.

```sh
PYTHONPATH=. python3 research/replay_registered_rpc.py ARTIFACTS DATA RE3-OB --base-url PINNED_DATASET_URL
PYTHONPATH=. python3 research/check_rpc_spans.py ARTIFACTS DATA RE3-OB PINNED_DATASET_URL
```
