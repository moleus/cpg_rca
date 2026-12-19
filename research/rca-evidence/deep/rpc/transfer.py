"""Fixed log/RPC comparison and scenario-level exact test. Additional settings exploratory."""

import sys, json, csv
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from source import cases, OB, CODE, ROOT, paths, save, duckdb
from eval.rca_rank import profiles, log_scores, fuse, SIGNALS, FRAME, ERROR, rank_bounds
from eval.rca_flow_projection import graph_scores
from stress import evidence, schema


def table(file):
    with open(file) as f:
        return list(csv.DictReader(f))


def sign(rows, x, y):
    # All repeat runs change sign together under exchangeability of paired classifiers.
    differences = Counter()
    for r in rows:
        differences[r["scenario"]] += int(int(r[x]) == 1) - int(int(r[y]) == 1)
    dist = Counter({0: 1})
    for change in differences.values():
        vals = Counter()
        for v, n in dist.items():
            vals[v + change] += n
            vals[v - change] += n
        dist = vals
    total = abs(sum(differences.values()))
    s = sum(n for v, n in dist.items() if abs(v) >= total)
    return (
        sum(v > 0 for v in differences.values()),
        sum(v < 0 for v in differences.values()),
        s / sum(dist.values()),
    )


def metrics(rows, k):
    vals = [int(r[k]) for r in rows]
    return (
        vals.count(1),
        sum(0 < v <= 3 for v in vals),
        round(sum(1 / v if v > 0 else 0 for v in vals) / len(rows), 5),
        vals.count(0),
    )


def compare(rows, x, y):
    a = sum(int(r[x]) == 1 and int(r[y]) != 1 for r in rows)
    b = sum(int(r[x]) != 1 and int(r[y]) == 1 for r in rows)
    return (a, b, *sign(rows, x, y))


def winner(scores, label):
    return (rank_bounds(scores, label) or (0, 0))[1]


def calc(cat, rpc, b, a):
    p = profiles(b, a)
    logs = log_scores(p)
    direct = [logs[k] for k in SIGNALS]
    flat, scoped, w = graph_scores(cat, b, a)
    words = evidence(b, a, rpc)
    engines = dict(
        logs=fuse(direct),
        error=logs["error_count"],
        delta=direct[0],
        stack=direct[1],
        volume=direct[2],
        drop=logs["volume_drop"],
        all_rpc=fuse(direct + [flat]),
        scope=fuse(direct + [scoped]),
        proto=fuse(direct + [words]),
        only_scope=scoped,
        only_proto=words,
        only_all=flat,
        scope_first=scoped or fuse(direct),
        proto_first=words or fuse(direct),
        omit_stack=fuse([direct[0], direct[2]]),
        omit_stack_rpc=fuse([direct[0], direct[2], scoped]),
    )
    return p, engines, w


def compute(job):
    item, file, ensemble, run = job
    key, dataset, target, fault, repeat, t, _, _, start, end = item
    cat = json.loads((OB / "cat.json").read_text())
    rows = []
    details = []
    links = []
    modes = [("base", 0, 300)]
    if run == "sensitivity":
        modes = [
            ("narrow", 0, 180),
            ("early", 0, 60),
            ("immediate", 0, 15),
            ("ahead", -120, 180),
            ("late", 120, 180),
            ("sham", -320, 300),
        ] + [
            (tag, 0, 300)
            for tag in (
                "post_only",
                "first_line",
                "no_frame",
                "silent",
                "silent_no_frame",
                "no_stack_errors",
            )
        ]
    with duckdb.connect(config={"threads": 1}) as con:
        con.execute(
            "create view logs as select * from read_parquet('"
            + str(file).replace("'", "''")
            + "')"
        )
        for mode, shift, width in modes:
            z = t + shift
            data = con.execute(
                """SELECT timestamp>=?,container_name,coalesce(message,''),count(*) FROM logs WHERE timestamp>=? AND timestamp<? GROUP BY ALL ORDER BY ALL""",
                [z, z - width, z + width],
            ).fetchall()
            b = []
            a = []
            for side, s, m, n in data:
                if mode == "post_only" and not side:
                    continue
                if mode.startswith("silent") and s == target:
                    continue
                if "no_frame" in mode and FRAME.search(m):
                    continue
                if mode == "first_line":
                    m = m.split("\n")[0]
                if mode == "no_stack_errors" and FRAME.search(m):
                    m = ""
                (a if side else b).append((s, m, n))
            p, methods, w = calc(cat, ensemble, b, a)

            def total(field):
                return sum(r[field] for r in p.values())

            meta = dict(
                case=key,
                dataset=dataset,
                scenario=key.rsplit("_", 1)[0],
                service=target,
                fault=fault,
                repeat=repeat,
                mode=mode,
                width=width,
                shift=shift,
                complete=int(z - width >= start and z + width - 1 <= end),
                visible=int(target in p),
                services=len(p),
                pre=total("before"),
                post=total("after"),
                pre_stack=total("stacks_before"),
                post_stack=total("stacks_after"),
                pre_error=total("errors_before"),
                post_error=total("errors_after"),
                scope_votes=len(methods["only_scope"]),
                proto_votes=len(methods["only_proto"]),
                same_set=int(set(methods["only_scope"]) == set(methods["only_proto"])),
            )
            rows.append(
                {
                    **meta,
                    **{name: winner(score, target) for name, score in methods.items()},
                }
            )
            if mode == "base":
                details.extend(
                    dict(case=key, service=s, **p.get(s, {})) for s in sorted(p)
                )
                for dest, parts in sorted(w.items()):
                    for part in parts:
                        for route in part["routes"]:
                            links.append(
                                dict(
                                    case=key,
                                    emitter=part["symptom_service"],
                                    dest=dest,
                                    rpc=route["rpc"],
                                    hops=route["method_hops"],
                                    before=part["before"],
                                    after=part["after"],
                                )
                            )
    return rows, details, links


def run(tag="base"):
    all_paths = paths("logs")
    rpc = schema()
    items = cases()
    out = []
    extra = []
    edges = []
    with ProcessPoolExecutor(2) as pool:
        for i, (r, d, e) in enumerate(
            pool.map(compute, [(item, all_paths[item[0]], rpc, tag) for item in items])
        ):
            out.extend(r)
            extra.extend(d)
            edges.extend(e)
            if (i + 1) % 10 == 0:
                print("done", i + 1, file=sys.stderr, flush=True)
    save(tag + ".csv", out)
    if tag == "base":
        save("counts.csv", extra)
        save("edges.csv", edges)
        old = {
            r["case"]: r for r in table(OB / "stress.csv") if r["mode"] == "original"
        }
        for row in out:
            if row["dataset"] == "RE3-OB":
                ref = old[row["case"]]
                for name, prior in [
                    ("logs", "logs"),
                    ("scope", "scoped+logs"),
                    ("proto", "proto+logs"),
                    ("all_rpc", "all+logs"),
                ]:
                    assert row[name] == int(ref[prior]), (name, row["case"])


def report():
    data = table(CODE / "base.csv")
    for dataset in ["RE2-OB", "RE3-OB"]:
        rows = [r for r in data if r["dataset"] == dataset]
        print(
            dataset,
            len(rows),
            "scenarios",
            len(set(r["scenario"] for r in rows)),
            "visible",
            sum(int(r["visible"]) for r in rows),
            "complete",
            sum(int(r["complete"]) for r in rows),
        )
        print(
            "PAIRED vs proto: wins losses, positive/negative groups, exact two-sided p"
        )
        print(compare(rows, "scope", "proto"))
        print("scope vs logs", compare(rows, "scope", "logs"))
        print("scope vs all", compare(rows, "scope", "all_rpc"))
        print("top1 top3 mrr missing")
        for name in list(rows[0])[list(rows[0]).index("logs") :]:
            print(name, *metrics(rows, name))
        print(
            "votes",
            sum(int(r["scope_votes"]) > 0 for r in rows),
            sum(int(r["proto_votes"]) > 0 for r in rows),
            "same targets",
            sum(int(r["same_set"]) for r in rows),
        )
        for field in ("service", "fault"):
            for v in sorted(set(r[field] for r in rows)):
                group = [r for r in rows if r[field] == v]
                print(
                    v,
                    len(group),
                    "visible",
                    sum(int(r["visible"]) for r in group),
                    "Top1 logs all scope proto",
                    *[
                        metrics(group, k)[0]
                        for k in ("logs", "all_rpc", "scope", "proto")
                    ],
                )
    if (CODE / "sensitivity.csv").exists():
        data += table(CODE / "sensitivity.csv")
        for dataset in ("RE2-OB", "RE3-OB"):
            print(dataset, "setting, complete | Top1 MRR [logs, all, scope, proto]")
            for mode in dict.fromkeys(r["mode"] for r in data):
                group = [
                    r for r in data if r["mode"] == mode and r["dataset"] == dataset
                ]
                print(
                    mode,
                    sum(int(r["complete"]) for r in group),
                    *[
                        metrics(group, k)[::2]
                        for k in ("logs", "all_rpc", "scope", "proto")
                    ],
                )


if __name__ == "__main__":
    if "--run" in sys.argv:
        run()
    if "--stress" in sys.argv:
        run("sensitivity")
    report()
