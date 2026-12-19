"""Sensitivity to how tightly a log attachment can be paired to the description."""

import sys, json, hashlib, os
from pathlib import Path
from collections import Counter
from acquire import CACHE, extract, read, save, build
from meta import HERE

sys.path.insert(0, str(HERE.parent))
from statistics_paired import sign


def run():
    desc = {
        **json.loads(
            (
                Path(os.environ.get("RCA_NEW", "/tmp/fresh")) / "work/logs.json"
            ).read_bytes()
        ),
        **json.loads(
            (Path(os.environ.get("RCA_DEEP", "/tmp/deep")) / "logs.json").read_bytes()
        ),
    }
    full = {}
    for r in read(HERE / "sources.csv"):
        k = r["issue"]
        raw = (CACHE / r["id"]).read_bytes()
        assert hashlib.sha256(raw).hexdigest() == r["sha256"]
        full.setdefault(k, []).extend(extract(raw))
    out = []

    def anchor(x):
        m = build.CLOCK.search(x[:180])
        return " ".join(x[m.start() :].split()) if m else None

    for k, lines in full.items():

        def common(func):
            return len(({func(s) for s in lines} & {func(s) for s in desc[k]}) - {None})

        out.append(
            dict(
                issue=k,
                whole=common(str.strip),
                clock_and_tail=common(anchor),
                long_clock_and_tail=common(
                    lambda x: anchor(x) if len(anchor(x) or "") >= 80 else None
                ),
            )
        )
    save("alignment.csv", out)


def report():
    flags = {r["issue"]: r for r in read(HERE / "alignment.csv")}
    data = [
        {**r, **flags[r["issue"]]}
        for r in read(HERE / "ranks.csv")
        if r["split"] != "dev"
    ]
    print("subset cases projects A B gains losses ticket_p project_p")
    for group in ["all", "shared", "whole", "clock_and_tail", "long_clock_and_tail"]:
        rows = [r for r in data if group == "all" or int(r[group])]
        hits = lambda tag: [int(0 < int(r[tag]) <= 10) for r in rows]
        x = hits("original")
        y = hits("combined")
        v = [b - a for a, b in zip(x, y)]
        by = Counter()
        for d, r in zip(v, rows):
            by[r["repo"]] += d
        print(
            group,
            len(rows),
            len(by),
            sum(x),
            sum(y),
            v.count(1),
            v.count(-1),
            round(sign(v), 6),
            round(sign(list(by.values())), 6),
        )


if __name__ == "__main__":
    if "--run" in sys.argv:
        run()
    report()
