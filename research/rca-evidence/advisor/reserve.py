"""Per-ticket quota for alternatives beyond direct or structural matches.
Runs on every report before the retrospective cohort selection.
"""

from common_a import AD, CACHE, read, write, indexed, by
from cv import matrix, anyof, c, select, rankpoints, fast
from risk import diff, hit
import numpy as np, gzip, json


def build():
    meta = indexed(read("casebook.csv"))
    out = []
    for project in sorted(by(meta.values(), "repo")):
        x, y = matrix(project)
        keys, bounds = json.loads((CACHE / (project + ".json")).read_bytes())
        with gzip.open(AD / "forests" / (project + ".json.gz")) as f:
            spec = json.load(f)["models"]["graph"]
        scores = fast.score(spec["artifact"], select(x, spec["panel"]))
        for k, i, j in zip(keys, bounds, bounds[1:]):
            direct = anyof(x[i:j], ["frame", "site"])
            routes = direct | anyof(
                x[i:j], ["from_stack", "to_stack", "from_site", "to_site", "data_flow"]
            )
            y0 = y[i:j]
            u = scores[i:j]
            rk = rankpoints(u)
            top = rk <= 10
            a = dict(
                issue=k,
                repo=project,
                size=len(u),
                direct=int(direct.sum()),
                direct_top=int((direct & top).sum()),
                retrieved=int(y0.any()),
            )
            for tag, group in [("point", direct), ("local", routes)]:
                other = ~group
                nonpoints = rankpoints(u * other)
                obs = rankpoints(u * group)
                n = int(other.sum())
                for q in range(11):
                    # Only move candidates when the ordinary top k would underfill the reserve.
                    outside = min(n, max(q, int(top.sum() - (top & group).sum())))
                    if q <= int((top & other).sum()) or q == 0:
                        pick = top
                    else:
                        pick = (other & (nonpoints <= outside)) | (
                            group & (obs <= 10 - outside)
                        )
                    assert pick.sum() <= 10
                    a[tag + str(q)] = int((pick & y0).any())
                    if q == 3:
                        a[tag + "_changed"] = int(not np.array_equal(pick, top))
            # Follow-up: engineer disqualifies all direct candidates, already inspected first ten.
            # Two explicit counters: budget follow through, and budget when anchors are independently known.
            a["expansion"] = int((y0 & (rk <= 20)).any())
            outside = ~direct
            reviewed = int((top & outside).sum())
            a["new10"] = int(
                (y0 & outside & (rankpoints(u * outside) <= reviewed + 10)).any()
            )
            a["overlap_leak"] = int((y0 & direct).any())
            a["raw"] = int((top & y0).any())
            assert a["raw"] == hit(meta[k]) == a["point0"] == a["local0"]
            out.append(a)
    write("reserve_rows.csv", out)


def summarize():
    rows = read("reserve_rows.csv")
    meta = indexed(read("casebook.csv"))
    tables = []
    for tag, cond in [
        ("all", lambda m: True),
        ("clean", lambda m: int(m["hard_clean"])),
        ("strict", lambda m: int(m["strict_clean"])),
        ("direct", lambda m: m["cohort"] in ["on_stack", "logger"]),
        ("high", lambda m: int(m["high"])),
        ("high_clean", lambda m: int(m["high"]) and int(m["hard_clean"])),
    ]:
        rr = [r for r in rows if cond(meta[r["issue"]])]
        repo = np.array([r["repo"] for r in rr])
        for m in ["point", "local"]:
            for q in range(11):
                new = np.array([int(r[m + str(q)]) for r in rr])
                orig = np.array([int(r["raw"]) for r in rr])
                tables.append(
                    dict(
                        group=tag,
                        model=m,
                        q=q,
                        initial=orig.sum(),
                        hits=new.sum(),
                        **diff(new - orig, repo),
                    )
                )
        if tag in ["clean", "strict"]:
            assert not any(int(r["overlap_leak"]) for r in rr)
            orig = np.array([int(r["expansion"]) for r in rr])
            new = np.array([int(r["new10"]) for r in rr])
            tables.append(
                dict(
                    group=tag,
                    model="after_review",
                    q=10,
                    initial=orig.sum(),
                    hits=new.sum(),
                    **diff(new - orig, repo),
                )
            )
    write("reserve.csv", tables)


if __name__ == "__main__":
    build()
    summarize()
