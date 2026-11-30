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

## Inspect changes in what a service logs

Pass `--template-evidence` to append an independent list of services:

```sh
python3 -m eval.rca_rank windows.json --window-seconds 300 --limit 3 --template-evidence
```

For each service, group non-empty messages by their HTTP route/status, Java
logger, structured event, caller/method, or normalized leading words. Compare
each template's fraction of that service's messages across the two windows.
The highest absolute difference is the service score. A score of 0.24 means a
24-percentage-point change. Template evidence needs at least ten messages from
the service in each window and five observations of the template across both.

A witness records the SHA-256 prefix (16 hex characters) of the normalized
template, both counts and window totals, and the direction of change. If
several templates tie for the largest change, the alphabetically first
normalized key supplies the witness and `templates_tied` gives their count.
Resolve its fingerprint locally with `template_key` and SHA-256. No message
text is included. Service names longer than 128 characters are hashed in
this list.

At most `min(--limit, 5)` services are shown. Service ties receive the same
rank. A tie group that straddles the boundary is omitted in full and
`tied_at_budget` is set. `positive_services` also counts services outside the
display budget. `abstentions` counts services with an empty window, a small
window, insufficient template support, or unchanged shares. The existing
candidate ranking is computed separately. An unusual mix can reflect a
rollout, workload shift, or broken operation. Inspect the event at the
recorded site and correlate a request before assigning a cause.
