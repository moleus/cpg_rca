import sys, gzip, json
from .report import by_key, hit, save, exact
from .data import rows, root


def compare(name):
    old = ["dev", "wave1"] if name == "study" else [name]

    def collect(prefix):
        return {k: r for w in old for k, r in by_key(prefix + "-" + w).items()}

    baseline = collect("mechanism")
    audit = collect("substance")
    changes = collect("changes")
    ranks = by_key("producer-" + name)
    assert baseline.keys() == ranks.keys() == audit.keys() == changes.keys()
    labels = {
        r["issue"]: r["hypothesis"]
        for f in ["mechanisms.csv", "wave1-reviews.csv", "reserve-reviews.csv"]
        for r in rows(f)
    }
    hard = []
    for k, r in ranks.items():
        b = baseline[k]
        strict = r["scope"] == "remote" and not int(r["visible"])
        assert int(r["retrieved"]) >= int(r["prior"]) == int(b["retrieved"])
        assert r["scope"] == b["scope"]
        p = r["repo"]
        snapshot = root / "remote" / p / (k + ".gz")
        gold = set(json.loads(gzip.decompress(snapshot.read_bytes()))["gold"])
        extra = root / "producer" / p / snapshot.name
        values = json.loads(gzip.decompress(extra.read_bytes()))["values"]
        frame_files = {method.rsplit(":", 1)[0] for method, v in values.items() if v[0]}
        outside = (
            strict and not {method.rsplit(":", 1)[0] for method in gold} & frame_files
        )
        changed = gold - set(json.loads(audit[k]["unchanged_keys"]))
        substantive = bool(
            changed.intersection(json.loads(r["producers_top"]))
        ) and hit(r, "producers")
        assert int(audit[k]["changed"]) == len(changed)
        stage = (
            "unmapped"
            if int(b["gold"]) == 0
            else "no_token_change"
            if not int(audit[k]["changed"])
            else "retrieval"
            if not int(r["retrieved"])
            else "rank"
            if not hit(r, "producers")
            else "incidental"
            if not substantive
            else "hit"
        )
        hard.append(
            dict(
                issue=k,
                repo=r["repo"],
                scope=r["scope"],
                hypothesis=labels.get(k, ""),
                delta_tags=changes[k]["delta_tags"],
                strict=int(strict),
                outside=int(outside),
                substantive_display=int(substantive),
                stage=stage,
                gold=b["gold"],
                changed=audit[k]["changed"],
                prior=int(int(r["prior"]) > 0),
                retrieved=int(int(r["retrieved"]) > 0),
                complete_pool=int(int(r["retrieved"]) == int(b["gold"]) > 0),
                sliced=int(int(r["proof_hits"]) > 0),
                via=r["via"],
                **{
                    m: int(hit(b, m)) for m in ["logs", "logpaths", "frames", "distant"]
                },
                **{
                    m: int(hit(r, m))
                    for m in [
                        "decoded",
                        "priority",
                        "history",
                        "routes",
                        "producers",
                        "paired",
                        "hidden",
                        "split",
                    ]
                },
            )
        )
    save("stages-" + name, hard)
    table = []

    def add(group, scope, ls):
        if not ls:
            return
        wins = sum(r["producers"] and not r["routes"] for r in ls)
        losses = sum(r["routes"] and not r["producers"] for r in ls)
        table.append(
            dict(
                group=group,
                scope=scope,
                n=len(ls),
                **{
                    m: sum(r[m] for r in ls)
                    for m in [
                        "substantive_display",
                        "prior",
                        "retrieved",
                        "complete_pool",
                        "sliced",
                        "logs",
                        "logpaths",
                        "frames",
                        "distant",
                        "decoded",
                        "priority",
                        "history",
                        "routes",
                        "producers",
                        "paired",
                        "hidden",
                        "split",
                    ]
                },
                wins=wins,
                losses=losses,
                p_exact=round(exact(wins, losses), 7),
            )
        )

    for scope in [
        "remote",
        "off_stack",
        "outside_frame_files",
        "hard_or_unknown",
        "unresolved",
        "unmapped",
        "all",
    ]:
        data = [
            r
            for r in hard
            if r["scope"] == scope
            or scope == "all"
            or (scope == "off_stack" and r["strict"])
            or (scope == "outside_frame_files" and r["outside"])
            or (
                scope == "hard_or_unknown"
                and r["scope"] in ["remote", "unmapped", "unresolved"]
            )
        ]
        add("all", scope, data)
        for p in sorted({r["repo"] for r in data}):
            add(p, scope, [r for r in data if r["repo"] == p])
        for h in sorted({r["hypothesis"] for r in data if r["hypothesis"]}):
            add("hypothesis_" + h, scope, [r for r in data if r["hypothesis"] == h])
        for t in sorted({t for r in data for t in r["delta_tags"].split()}):
            add("edit_" + t, scope, [r for r in data if t in r["delta_tags"].split()])
    save("scorecard-" + name, table)
    for r in table:
        if r["group"] == "all":
            print(r)


if __name__ == "__main__":
    compare(sys.argv[2])
