# Does local code context improve service ranking?

The experiment adds one source of ranking evidence to a log baseline. An
increased error prefix votes for the target of an RPC found near that logger
in existing FLOW artifacts. The vote carries a source witness. It can suggest
what to inspect even when the dependency emits no useful log.

## Reproduce

Run the checked-in aggregate snapshot with Python 3.11+.

```sh
python3 -m unittest discover -s tests -p 'test_rca_*.py'
python3 -m eval.rca_rank_benchmark experiments/rca-rank/re3-profiles.jsonl \
    --catalog experiments/rca-rank/ob-rpc-projection.json > report.json
python3 -m eval.rca_rank_benchmark experiments/rca-rank/re3-profiles.jsonl \
    --case re3ob_adservice_f3_1 --budget 3
```

With the builder outputs and the RCAEval RE3 parquet files, rebuild both
inputs. The local dataset directory has a cases.csv with case, dataset,
fault, root_cause_service and inject_time columns. Each case subdirectory
contains logs.parquet. The three columns read are timestamp in seconds,
container_name and message.

```sh
python3 -m eval.rca_flow_projection builder-output/ > projection.json
python3 -m pip install pyarrow==26.0.1
python3 -m eval.rca_rank_benchmark rebuilt.jsonl --extract re3/ \
    --catalog projection.json --offset 0 > rebuilt-report.json
```

The feature snapshot includes all 90 local RE3 cases, 30 per system, and a
SHA-256 of every source Parquet. It contains numeric scores and static
source references. Raw application log messages are absent. The ranking
recipe receives no fault or service label as a feature. The evaluator reads
labels after scoring. [RCAEval](https://arxiv.org/abs/2412.17015)

## Protocol and result

The two windows cover 300 seconds each, aligned on the known injection
time. Reported Top-k uses the worst rank in a tie. The report includes raw
candidate recall, Recall@5, fixed-pool conditional ranking and
end-to-end ranking. The common reranker pool is the log-only shortlist
that certainly fits within five slots. Missing evidence yields no vote.
The 30 runs per system include repeated injections of the same mechanisms.

| Online Boutique, 30 cases | Top-1 | Top-3 | Recall@5 | MRR |
| --- | ---: | ---: | ---: | ---: |
| Stack change | 18 | 18 | 18 | 0.600 |
| Normalized volume change | 20 | 25 | 26 | 0.771 |
| Log RRF | 18 | 27 | 29 | 0.756 |
| Log RRF + unscoped service RPCs | 24 | 28 | 30 | 0.882 |
| Log RRF + RPCs scoped to the log | 25 | 30 | 30 | 0.900 |

On the same fixed pool of 29 hits, log RRF ranks 18 first and the scoped
variant ranks 25 first. Seven cases improve to first place overall. They
are all from the adservice F3, emailservice F3 and emailservice F4 groups.
The negative control permutes target identities with fixed seeds 0–15
and keeps the symptom weights. Its mean Top-1 is 16.4, range 12–18.
This is a sanity check, with no inference about statistical significance.

With boundary offsets of −60, 0 and +60 seconds, Online Boutique Top-1
for logs is 18, 18 and 6. With the scoped RPC signal it is 25, 25 and 20.
The volume-only baseline is 17, 20 and 21. An offset changes both windows.
On Sock Shop and Train Ticket, outside the available static catalog, log
RRF at offset 0 gets 26/30 and 1/30 Top-1 respectively. This experiment
uses injected-service labels. It does not evaluate recovery of the
underlying fault mechanism or the effect on agent decisions.

## What the graph contributes

Projection walks back up to six CFG edges from a logger to the nearest
layer with a known typed RPC. It expands an internal call by up to two
further method edges. The witness stores the matching prefix, alternative
RPCs, method, guard, source lines and FLOW artifact name. A printf
literal prefix can be recovered from the logger expression. Routes are
potential code relationships. Build equivalence and request correlation
are unverified on RE3. Ambiguous templates and targets share votes.
BFS retains one shortest witness per RPC/logger pair.

For `failed to retrieve ads`, the catalog reports the true branch of
`err != nil` in `chooseAd`, the preceding `getAd` call and the typed
`AdServiceClient.GetAds` RPC. The proposed check is to look up that RPC's
status for a correlated request. This can distinguish a server exception
from a deadline or transport error. A generic message such as
`request error` may supply no usable scoped route.

The Online Boutique projection is 10,669 bytes. It was generated from
264 files containing 5,865,037 bytes of FLOW and trie artifacts. Online
ranking can use the projection without reopening the CPG or the FLOW
files. The experiment does not measure the cost of extracting equivalent
summaries straight from OpenSearch source. The projection is deliberately
limited to recognized typed client calls and available FLOW. The
implementation keeps raw log features active when the graph has no route.

## Next comparison

Provide the same top candidates, logs and budget to an agent with and
without the static witnesses. Score whether it proposes a discriminating
next check and cites the supporting observation. Keep version match and
request correlation explicit. Run on a separate system with confirmed
failure mechanisms before adopting the ranker as a default.

Relevant comparisons include code context for diagnosis in
[SherLog](https://www.eecg.toronto.edu/~yuan/papers/asplos10-sherlog.pdf) and
[COCA](https://arxiv.org/abs/2503.23051), and fixed-pool evaluation in
[DecompRCA](https://arxiv.org/abs/2609.36686).
