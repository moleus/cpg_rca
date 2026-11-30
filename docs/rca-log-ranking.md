# Rank incident candidates from logs

The ranker takes a baseline window and an incident window of equal duration.
Each window contains rows of service name, log text and a positive count.

```json
{
  "before": [["gateway", "request complete", 420], ["catalog", "lookup", 410]],
  "after": [["gateway", "request failed", 40], ["catalog", "lookup", 50]]
}
```

```sh
python3 -m eval.rca_rank windows.json --window-seconds 300 --limit 5
python3 -m unittest discover -s tests -p test_rca_rank.py
```

Candidate sources include changes in error rate and count, stack traces and
log volume. The ranker groups tied candidates at the inspection boundary and
reports the counts behind its proposed next check. A zero-evidence service
receives no vote. Log text currently uses JVM, .NET and Python stack patterns.
Scores are inspection priorities. They can reflect a symptom, a broken
dependency, or a change in telemetry.

The individual scores provide baselines. RRF combines ranks without requiring
the same score scale across channels. A candidate can be retrieved through
a stack trace even when the static log catalog has no match. A service that
goes quiet can enter through a baseline volume change. Both are hypotheses
that need corroboration. [Reciprocal Rank Fusion](https://cormack.uwaterloo.ca/cormack/cormacksigir09-rrf.pdf)

The score layer can run alongside the existing online FSM. It consumes logs
that can include incomplete chains and messages outside the static alphabet.
The output identifies services worth checking. It takes an independent source
of evidence to distinguish two mechanisms inside a service.
