"""Cross-check dense counts with the original resolver, one entire parent per repo."""

import zlib
from collections import Counter, defaultdict
from functools import lru_cache

from common import HERE, WORK, cohort, decode, read, was_body
from frozen import Frozen


def check(case):
    case_key = case["key"]
    v = Frozen(case)
    v.snapshot(case)
    raw = Counter()
    bodies = {}
    postings = defaultdict(list)
    for sha, multiplicity in Counter(v.files).items():
        source, ds, packed = v.con.execute(
            "select source,defs,calls from blobs where sha=?", (sha,)
        ).fetchone()
        data = zlib.decompress(source)
        definitions = decode(ds)
        bodies[sha] = [was_body(data, d) for d in definitions]
        for mid, (owner, method, n, *_) in enumerate(definitions):
            point = (v.bid[sha], mid)
            if owner:
                postings[owner, method, n].extend(point)
            postings["", method, n].extend(point)
        for _, _, _, owner, method, n in decode(packed):
            raw[owner, method, n] += multiplicity

    # Hold the resolver's decision logic constant and independently rebuild
    # just the lookup table from the source declarations of the selected tree.
    @lru_cache(maxsize=2048)
    def hits(kind, owner, method, n):
        assert kind == "D"
        return postings.get((owner, method, n), ())

    v.hits = hits
    result = Counter()
    for (owner, method, n), amount in raw.items():
        targets, strong = v.resolve([None, None, None, owner, method, n])
        if not targets:
            continue
        kind = "typed" if strong else "weak"
        labels = ["resolved", kind + ("_unique" if len(targets) == 1 else "_many")]
        if len(targets) == 1:
            f, m = targets[0]
            key = v.files[f]
            if bodies[key][m]:
                labels.append(kind + "_body")
        for label in labels:
            result[label] += amount
            result[label + "_args"] += amount * n
        result[kind + "_edges"] += amount * len(targets)
    v.close()
    expected = next(
        r
        for r in read(
            HERE / "issues.csv"
            if (HERE / "issues.csv").exists()
            else WORK / (case["repo"] + "_inventory.csv")
        )
        if r["issue"] == case_key
    )
    assert sum(raw.values()) == int(expected["calls"])
    assert all(int(expected[k]) == value for k, value in result.items())
    print(
        case_key, len(raw), "signatures", sum(raw.values()), "calls match", flush=True
    )


if __name__ == "__main__":
    for group in cohort().values():
        check(sorted(group, key=lambda x: x["key"])[len(group) // 2])
