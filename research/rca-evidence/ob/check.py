from eval.rca_rank import profiles, log_scores, fuse, SIGNALS, ERROR, FRAME, rank_bounds
import re, json
from pathlib import Path
from eval.rca_flow_projection import graph_scores
from collections import Counter
import duckdb as d, hashlib, csv

cat = json.load(open("cat.json"))
ob = json.load(open("ob.json"))
times = dict(d.sql("""select "case",inject_time from '8*.parquet'""").fetchall())
rows = []
features = {}
services = sorted(set().union(*(x["logs"]["volume_change"] for x in ob)))
print(services)
for x in ob:
    c = x["case"]
    t = times[c]
    f = c + ".parquet"
    label = x["label"]
    assert hashlib.sha256(Path(f).read_bytes()).hexdigest() == x["input_sha256"]
    data = d.sql(
        f"""select timestamp>={t},container_name,message,count(*) from '{f}' where timestamp>={t - 300} and timestamp<{t + 300} group by all"""
    ).fetchall()
    row = {"case": c}
    for mode in ("", "noStack_"):
        b, a = [
            [
                (s, m or "", n)
                for z, s, m, n in data
                if z == side and (not mode or not FRAME.search(m or ""))
            ]
            for side in (False, True)
        ]
        p = profiles(b, a)
        logs = log_scores(p)
        flat, scope, w = graph_scores(cat, b, a)
        if not mode:
            assert {
                k: {s: v for s, v in vs.items() if v > 0} for k, vs in logs.items()
            } == x["logs"]
            assert scope == x["scoped_rpc"] and flat == x["all_rpc"]
            row.update(
                n=len(p),
                pre=sum(v["stacks_before"] for v in p.values()),
                post=sum(v["stacks_after"] for v in p.values()),
            )
        direct = [logs[k] for k in SIGNALS]
        e = logs["error_count"]
        top = max(e, key=e.get)
        txt = Counter()
        full = Counter()
        literal = Counter()
        for s, m, n in a:
            if re.search(r"\berror\b", m, re.I):
                literal[s] += n
            if not (ERROR.search(m) or FRAME.search(m)):
                continue
            for name in services:
                if name in m.lower():
                    full[name] += n
                if re.search(
                    r"\b" + name.removesuffix("service") + r"(?:s|service)?\b", m, re.I
                ):
                    txt[name] += n
        freq = Counter()
        for s, m, n in a:
            if ERROR.search(m) or FRAME.search(m):
                key = s, tuple(re.findall(r"[a-z]+", m.lower())[:4])
                freq[key] += n
        features[c, mode] = (freq, direct, label)
        learned = Counter(
            y["label"]
            for y in ob
            if y["case"][:-1] != c[:-1]
            and max(y["logs"]["error_count"], key=y["logs"]["error_count"].get) == top
        )
        templates = Counter()
        for s, m, n in a:
            for prefix, target in [
                ("failed to retrieve ads", "adservice"),
                ("failed to send order confirmation to", "emailservice"),
            ]:
                if prefix in m.lower():
                    templates[target] += n
        for k, v in {
            **logs,
            "literal": literal,
            "names": full,
            "stem": txt,
            "logs": fuse(direct),
            "all": fuse(direct + [flat]),
            "scope": fuse(direct + [scope]),
            "scopeOnly": scope,
            "templates": templates,
            "templatesLogs": fuse(direct + [templates]),
            "stackOrTemplate": logs["stack_change"]
            if any(logs["stack_change"].values())
            else templates,
            "stemLogs": fuse(direct + [txt]),
            "learned": learned,
            "stackOrLearned": logs["stack_change"]
            if any(logs["stack_change"].values())
            else learned,
        }.items():
            row[mode + k] = (rank_bounds(v, label) or (0, 0))[1]
    rows.append(row)
for row in rows:
    c = row["case"]
    for mode in ("", "noStack_"):
        freq, direct, label = features[c, mode]
        votes = Counter()
        for (case, md), (other, _, target) in features.items():
            if mode == md and case[:-1] != c[:-1]:
                if (
                    freq
                    and other
                    and min(freq, key=lambda k: (-freq[k], k))
                    == min(other, key=lambda k: (-other[k], k))
                ):
                    votes[target] += 1
        for k, v in [
            ("prefix", votes),
            ("prefixLogs", fuse(direct + [votes])),
            ("prefixStack", direct[1] if any(direct[1].values()) else votes),
        ]:
            row[mode + k] = (rank_bounds(v, label) or (0, 0))[1]
    assert row["scope"] == row["templatesLogs"]
    if row["scope"] != row["prefixLogs"]:
        print(c, row["scope"], row["prefixLogs"], features[c, ""][0].most_common(1))
for k in list(rows[0])[1:]:
    r = [y[k] for y in rows]
    print(
        k,
        sum(r)
        if k in ["pre", "post"]
        else (Counter(r), round(sum(1 / i for i in r if i) / 30, 4)),
    )
with open("results.csv", "w") as f:
    out = csv.DictWriter(f, fieldnames=rows[0])
    out.writeheader()
    out.writerows(rows)
