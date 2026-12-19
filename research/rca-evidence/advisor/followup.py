"""Exploratory: preserve the first ten. What should the next ten slots show?"""

from common_a import read, write, indexed, by, CACHE, AD
from cv import matrix, fast, select, rankpoints, masks, hitrank, c
from risk import diff, hit
import json, gzip, numpy as np
from scipy.stats import beta


def stages():
    rows = read("casebook.csv")
    out = []
    for group, rr in [
        ("all", rows),
        ("clean", [r for r in rows if int(r["hard_clean"])]),
        ("strict", [r for r in rows if int(r["strict_clean"])]),
    ]:
        for first, last in [
            ("text", "calls"),
            ("calls", "headers"),
            ("headers", "graph"),
            ("jvm", "graph"),
            ("gate", "gate_flow"),
        ]:
            gained = [r for r in rr if int(r["can_" + last]) > int(r["can_" + first])]
            assert not any(int(r["can_" + last]) < int(r["can_" + first]) for r in rr)
            n = len(gained)
            top = sum(hit(r, last) for r in gained)
            out.append(
                dict(
                    group=group,
                    old=first,
                    new=last,
                    extra=n,
                    top10=top,
                    top30=sum(hit(r, last, 30) for r in gained),
                    best=min([int(r[last]) for r in gained if int(r[last])] or [0]),
                    iid_upper95=round(beta.ppf(0.95, top + 1, n - top), 5)
                    if n > top
                    else 1.0,
                )
            )
    write("extra.csv", out)


def replay():
    out = []
    for repo in sorted(by(read("casebook.csv"), "repo")):
        x, y = matrix(repo)
        keys, bounds = json.loads((CACHE / (repo + ".json")).read_bytes())
        spec = json.loads(
            gzip.decompress((AD / "forests" / (repo + ".json.gz")).read_bytes())
        )["models"]["graph"]
        scores = fast.score(spec["artifact"], select(x, spec["panel"]))
        use = masks(x)
        for k, i, j in zip(keys, bounds, bounds[1:]):
            s = scores[i:j]
            v = y[i:j]
            r = rankpoints(s)
            first = r <= 10
            a = dict(
                issue=k, repo=repo, first=int((v & first).any()), original=hitrank(s, v)
            )
            for tag, group in [
                ("extra", ~use["jvm"][i:j]),
                ("route", c(x[i:j], "data_flow") > 0),
            ]:
                other = group & ~first
                order = rankpoints(s * other)
                a[tag + "_available"] = int(other.sum())
                a[tag + "_rank"] = hitrank(s * other, v)
                for q in range(11):
                    extra = other & (order <= q)
                    pool = ~(extra | first)
                    # Preserve the first ten occupied slots. Don't resolve ties at the cutoff by ID.
                    if q == 0:
                        chosen = r <= 20
                    else:
                        chosen = (
                            first
                            | extra
                            | (
                                pool
                                & (
                                    rankpoints(s * pool)
                                    <= 20 - first.sum() - extra.sum()
                                )
                            )
                        )
                    assert chosen.sum() <= 20
                    a[tag + str(q)] = int((v & chosen).any())
            out.append(a)
    write("follow_rows.csv", out)


def report():
    meta = indexed(read("casebook.csv"))
    rows = read("follow_rows.csv")
    totals = []
    for key, req in [
        ("all", lambda r: True),
        ("clean", lambda r: int(r["hard_clean"])),
        ("strict", lambda r: int(r["strict_clean"])),
        ("high_clean", lambda r: int(r["hard_clean"]) and int(r["high"])),
        (
            "previously_missing",
            lambda r: int(r["hard_clean"]) and int(r["can_graph"]) > int(r["can_jvm"]),
        ),
    ]:
        rr = [r for r in rows if req(meta[r["issue"]])]
        assert all(int(r["original"]) == int(meta[r["issue"]]["graph"]) for r in rr)
        repos = np.array([r["repo"] for r in rr])
        for tag in ["extra", "route"]:
            before = np.array([int(r[tag + "0"]) for r in rr])
            for q in range(11):
                after = np.array([int(r[tag + str(q)]) for r in rr])
                totals.append(
                    dict(
                        group=key,
                        tag=tag,
                        q=q,
                        before=before.sum(),
                        after=after.sum(),
                        **diff(after - before, repos),
                    )
                )
    write("follow.csv", totals)


if __name__ == "__main__":
    stages()
    replay()
    report()
