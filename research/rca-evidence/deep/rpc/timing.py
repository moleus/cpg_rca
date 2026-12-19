"""Independent raw-parquet replay of server time and strong controls without span links."""

from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from itertools import groupby
import sys, math
from source import save, CODE, duckdb
from train_source import cases, paths
from transfer import winner, table, compare, metrics

VERBS = set("GET HEAD PUT POST DELETE PATCH OPTIONS".split())


def quantile(values, q=0.95):
    return sorted(values)[math.ceil(len(values) * q) - 1] if values else 0


def union(pieces):
    # Independent sweep at segment boundaries. At a shared boundary, finish first.
    markers = sorted(x for a, b in pieces if b > a for x in [(a, 1), (b, -1)])
    total = active = last = 0
    for t, delta in markers:
        if active:
            total += t - last
        last = t
        active += delta
    assert active == 0
    return total


def within(rows, inj, service):
    # Grouped by service, already sorted by start. Current timestamp alone determines
    # when a handler is added/removed from the list of simultaneous requests.
    handlers = []
    clients = []
    actor = {}
    for time, duration, op, trace, sid, parent, unique in rows:
        stop = time + duration
        if op in VERBS:
            clients.append((time, stop, trace, parent, unique))
            continue
        if unique:
            actor[trace, sid] = len(handlers)
        handlers.append((time, stop, unique))
    live = []
    next_index = 0
    assignments = defaultdict(list)
    counts = Counter()
    for start, finish, trace, parent, unique in clients:
        while next_index < len(handlers) and handlers[next_index][0] <= start:
            live.append(next_index)
            next_index += 1
        live = [i for i in live if handlers[i][1] > start]
        covering = [i for i in live if handlers[i][1] >= finish]
        actual = actor.get((trace, parent)) if unique else None
        if actual is not None:
            lo, hi, _ = handlers[actual]
            if min(hi, finish) > max(lo, start):
                assignments["linked", actual].append((max(lo, start), min(hi, finish)))
            else:
                actual = None
        if covering:
            newest = covering[-1]
            assignments["time", newest].append((start, finish))
            if len(covering) == 1:
                assignments["unambiguous", newest].append((start, finish))
        if live:
            j = live[-1]
            assignments["closest", j].append((start, min(finish, handlers[j][1])))
        if inj - 300000000 <= start < inj + 300000000:
            counts["children"] += 1
            counts["multiple"] += int(len(covering) > 1)
            counts["id_matches"] += int(actual is not None)
            counts["time_matches"] += int(bool(covering))
            counts["both_same"] += int(bool(covering) and covering[-1] == actual)
            counts["no_cover"] += int(not covering)
    prepost = []
    for lo, hi in [(inj - 300000000, inj), (inj, inj + 300000000)]:
        fields = defaultdict(list)
        for i, (start, stop, uniq) in enumerate(handlers):
            if not lo <= start < hi:
                continue
            duration = stop - start
            if uniq:
                fields["base"].append(duration)
                fields["linked"].append(duration - union(assignments["linked", i]))
            # No ID or duplicate screening used for time-only alternatives.
            fields["raw"].append(duration)
            for name in ["time", "unambiguous", "closest"]:
                val = duration - union(assignments[name, i])
                assert val >= 0
                fields[name].append(val)
        payload = [b - a for a, b, *_ in clients if lo <= a < hi]
        n = len(fields["raw"])
        out = {"n": len(fields["base"]), "raw_n": n, "outgoing": len(payload)}
        for name in ("base", "linked", "raw", "time", "unambiguous", "closest"):
            values = fields[name]
            out[name] = quantile(values)
            out[name + "_avg"] = sum(values) / max(1, len(values))
            if name in ("raw", "linked"):
                for level in (0.50, 0.75, 0.9, 0.99):
                    out[name + str(int(level * 100))] = quantile(values, level)
        # No linkage: sum of all client and server durations in each service window.
        out["mass"] = max(0, (sum(fields["raw"]) - sum(payload)) / max(n, 1))
        out["tails"] = max(0, out["raw"] - quantile(payload))
        prepost.append(out)
    return prepost, counts


def predict(file, t):
    # No operation names or identifiers are published. Use independent Python association.
    with duckdb.connect(config={"threads": 1, "memory_limit": "1GB"}) as con:
        result = con.execute(
            """WITH x AS (
        SELECT lower(serviceName) as service,startTime,duration,operationName,traceID,spanID,parentSpanID,
        count(*) over (partition by traceID,spanID)=1 AS singleton
        FROM read_parquet(?) WHERE traceID IS NOT NULL AND spanID IS NOT NULL)
        SELECT * FROM x WHERE startTime>=? AND startTime<? AND duration>=0 AND service<>''
        AND (operationName IN ('GET','HEAD','PUT','POST','DELETE','PATCH','OPTIONS')
             OR regexp_matches(operationName,'^(GET|HEAD|PUT|POST|DELETE|PATCH|OPTIONS) /'))
        ORDER BY service,startTime,duration,operationName""",
            [str(file), t - 660000000, t + 330000000],
        ).fetchall()
    scores = defaultdict(Counter)
    details = []
    total = Counter()
    for s, rows in groupby(result, key=lambda r: r[0]):
        (a, b), counts = within([r[1:] for r in rows], t, s)
        total.update(counts)
        details.append(
            dict(
                service=s,
                **{"before_" + k: v for k, v in a.items()},
                **{"after_" + k: v for k, v in b.items()},
            )
        )
        for k in a:
            if k in ["n", "raw_n", "outgoing"]:
                continue
            field = "n" if k.startswith(("base", "linked")) else "raw_n"
            scores[k][s] = (
                max(0, (b[k] + 1) / (a[k] + 1) - 1)
                if min(a[field], b[field]) >= 20
                else 0
            )
    return scores, details, total


def one(job):
    item, file = job
    scores, features, counts = predict(file, item[5] * 1000000)
    k = item[0]
    row = dict(
        case=k,
        dataset=item[1],
        scenario=k.rsplit("_", 1)[0],
        service=item[2],
        **counts,
        **{name: winner(score, item[2]) for name, score in scores.items()},
    )
    return row, [dict(case=k, **r) for r in features]


def run():
    files = paths()
    out = []
    feat = []
    with ProcessPoolExecutor(2) as pool:
        for i, (r, f) in enumerate(
            pool.map(one, [(c, files[c[0]]) for c in cases()]), 1
        ):
            out.append(r)
            feat.extend(f)
            if not i % 10:
                print(i, file=sys.stderr, flush=True)
    save("timing.csv", out)
    save("timing_features.csv", feat)


def report():
    data = table(CODE / "timing.csv")
    primary = {
        r["case"]: r for r in table(CODE / "train_scores.csv") if r["mode"] == "base"
    }
    assert len(data) == len(primary) == 120
    for r in data:
        for k, o in [("base", "duration"), ("linked", "residual")]:
            assert r[k] == primary[r["case"]][o], (
                r["case"],
                k,
                r[k],
                primary[r["case"]][o],
            )
    feats = {(r["case"], r["service"]): r for r in table(CODE / "timing_features.csv")}
    cnt = 0
    for row in table(CODE / "train_features.csv"):
        r = feats[row["case"], row["service"]]
        for prefix in ["before_", "after_"]:
            for k, o in [("base", "duration"), ("linked", "residual"), ("n", "n")]:
                assert int(r[prefix + k]) == int(row[prefix + o]), (
                    row["case"],
                    row["service"],
                    prefix + k,
                )
                cnt += 1
    print("independently verified", cnt, "counts and p95 values, 240 ranks")
    for split in ["all", "RE2-TT", "RE3-TT"]:
        rows = [r for r in data if split == "all" or r["dataset"] == split]
        print(
            split,
            len(rows),
            "child occupancy",
            [
                (k, sum(int(r[k]) for r in rows))
                for k in (
                    "children",
                    "multiple",
                    "id_matches",
                    "time_matches",
                    "both_same",
                    "no_cover",
                )
            ],
        )
        for baseline in ["raw_avg", "mass", "time_avg"]:
            print("linked_avg vs", baseline, compare(rows, "linked_avg", baseline))
        print("method top1 top3 mrr missing, linked wins losses positive negative p")
        for k in list(rows[0])[list(rows[0]).index("base") :]:
            print(k, *metrics(rows, k), *compare(rows, "linked", k))


if __name__ == "__main__":
    if "--run" in sys.argv:
        run()
    report()
