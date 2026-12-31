"""Cross-check a completed W1 run from regenerated observations and incoming edges."""
from collections import Counter, defaultdict
import csv
import hashlib
import json
from pathlib import Path
from statistics import median, quantiles
import sys

from motifs import N, SIZE, WORLDS, case, observe


def reference(obs):
    """Independently enumerate each destination's direct paths and predecessors."""
    parents, neighbours = defaultdict(dict), defaultdict(set)
    outgoing = Counter()
    for e in obs.edges:
        u, v = e.tail, e.head
        neighbours[u].add(v)
        neighbours[v].add(u)
        if e.kind == "REF":
            continue
        if e.kind == "FLOW":
            v, u = u, v
        if u not in parents[v]:
            outgoing[u] += 1
        parents[v][u] = min(e.alternatives, parents[v].get(u, e.alternatives))
    root = obs.anchor
    near = neighbours[root]
    denominators = {}
    dist = {}
    for x, _, _ in obs.candidates:
        dist[x] = 1 if x in near else (2 if near & neighbours[x] else 3)
        costs = []
        for u, m in parents[x].items():
            if u == root:
                costs.append(m)
            elif root in parents[u]:
                costs.append(parents[u][root] * outgoing[u] * m)
        if costs:
            denominators[x] = min(costs) * outgoing[root] * len(parents[x])
    order = {}
    keys = {"specific": lambda row: denominators.get(row[0], float("inf")),
            "text": lambda row: 0, "distance": lambda row: dist[row[0]],
            "class": lambda row: row[2] != obs.class_hint}
    for arm, key in keys.items():
        order[arm] = [x[0] for x in sorted(obs.candidates, key=lambda r: (key(r), -r[1], r[0]))]
    return order, denominators


def verify(directory):
    if not __debug__:
        raise RuntimeError("run without -O")
    metrics = json.loads((directory / "metrics.json").read_text())
    with ((directory / "queries.csv").open(newline="") as q,
          (directory / "paths.jsonl").open() as p,
          (directory / "cpu.csv").open(newline="") as t):
        rows, times = csv.DictReader(q), csv.DictReader(t)
        mixed = []
        durations = defaultdict(list)
        for world in WORLDS:
            result = metrics["worlds"][world]
            arms = result["arms"]
            hits = {a: [] for a in arms}
            for i in range(N):
                r, time, paths = next(rows), next(times), json.loads(next(p))
                for record in (r, time, paths):
                    assert record["world"] == world and int(record["query"]) == i
                c, true, neutral = case(i)
                obs = observe(i, c, world)
                assert len(obs.candidates) == SIZE
                payload = [obs.anchor, obs.class_hint, obs.candidates,
                           [[e.tail, e.head, e.kind, e.alternatives] for e in obs.edges]]
                raw = json.dumps(payload, separators=(",", ":")).encode()
                assert r["input_sha256"] == hashlib.sha256(raw).hexdigest()
                gold = neutral if world == "null_label" else true
                assert int(r["gold"]) == paths["target"]["node"] == gold
                order, costs = reference(obs)
                for a in arms:
                    if world == "mixed":
                        durations[a].append(int(time[a+"_ns"]) / 1000)
                    pos = int(r[a+"_rank"])
                    assert 1 <= pos <= SIZE and int(time[a+"_ns"]) > 0
                    if a in order:
                        assert order[a][pos-1] == gold, (world, i, a)
                    assert int(r[a+"_hit"]) == (pos <= 10)
                    hits[a].append(pos <= 10)
                assert paths["winner"]["node"] == order["specific"][0]
                for name in ("target", "winner", "rival"):
                    item = paths[name]
                    if item:
                        assert item["denominator"] == costs.get(item["node"])
                        assert item["node"] == order["specific"][item["rank"]-1]
                if world in ("flat", "disconnected"):
                    assert order["specific"] == order["distance"] == order["text"]
                if world in ("positive", "direction", "type", "fanout", "fanin", "uncertainty"):
                    assert hits["specific"][-1]
                if world in ("hub_cause", "wrong_confidence"):
                    assert not hits["specific"][-1]
            for a in arms:
                assert sum(hits[a]) == arms[a]["top10"]
                if a != "specific":
                    pair = Counter(zip(hits["specific"], hits[a]))
                    cells = result["specific_vs"][a]
                    assert [cells[x] for x in ("wins", "losses", "both", "neither")] == [
                        pair[True, False], pair[False, True], pair[True, True], pair[False, False]]
            if world == "mixed":
                mixed = hits["specific"]
                for arm in ("text", "class", "distance", "specific"):
                    times_us = durations[arm]
                    print(arm, "CPU us p50 / p95", round(median(times_us), 2),
                          round(quantiles(times_us, n=20)[18], 2))
            if world == "wrong_edges":
                print("mixed to wrong_edges", Counter(zip(mixed, hits["specific"])))
            print(world, "verified", N, flush=True)
        for stream in (rows, times, p):
            assert next(stream, None) is None


if __name__ == "__main__":
    verify(Path(sys.argv[1]))
