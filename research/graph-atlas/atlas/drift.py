import gzip, json, subprocess, re
from collections import Counter
from datetime import datetime
from functools import lru_cache
from .data import queries, root
from .report import by_key, read, save


def scan():
    selected = [
        dict(r, dataset="study", hit="")
        for r in read("stages-study")
        if r["repo"] in ("flink", "zookeeper")
    ] + read("through-six")
    assert len(selected) == 526
    reports = queries()
    pairs = by_key("zookeeper") | by_key("flink")
    wanted = {r["issue"] for r in selected}
    for g in ("reserve", "next", "fourth", "fifth", "sixth"):
        pairs.update(by_key(g + "-pairs"))
        for p in (root / g / "jira").glob("*/*.json"):
            for item in json.loads(p.read_bytes())["issues"]:
                if item["key"] in wanted:
                    reports[item["key"]] = item["fields"]
    out = []
    for r in selected:
        p, k = r["repo"], r["issue"]
        pair = pairs[k]
        created = datetime.fromisoformat(reports[k]["created"])
        assert created.utcoffset() is not None
        clock = int(created.timestamp())

        def git(*args):
            return subprocess.check_output(["git", "-C", root / (p + ".git"), *args])

        parent = pair["parent"]
        before, after = map(
            int, git("show", "-s", "--format=%ct", parent, pair["fix"]).splitlines()
        )
        at = (
            parent
            if before <= clock
            else git(
                "rev-list", "--first-parent", "-1", "--before=@" + str(clock), parent
            )
            .decode()
            .strip()
        )
        if at:
            assert int(git("show", "-s", "--format=%ct", at)) <= clock
        data = json.loads(
            gzip.decompress((root / "remote" / p / (k + ".gz")).read_bytes())
        )

        @lru_cache(maxsize=128)
        def file(rev, path):
            return git("show", rev + ":" + path).splitlines()

        c = Counter()
        for identifier in data["gold"]:
            path, start, end = re.fullmatch(r"(.+):(\d+)-(\d+) .+", identifier).groups()
            if not at:
                c["unknown"] += 1
                continue
            if at == parent:
                c["unchanged"] += 1
                continue
            if not git("ls-tree", at, "--", path):
                c["absent"] += 1
                continue
            lo, hi = int(start) - 1, int(end)
            old = file(at, path)
            target = file(parent, path)[lo:hi]
            assert target and len(target) == hi - lo
            if old[lo:hi] == target:
                c["unchanged"] += 1
            elif b"\n".join(target) in b"\n".join(old):
                c["shifted"] += 1
            else:
                c["different"] += 1
        assert sum(c.values()) == len(data["gold"])
        out.append(
            dict(
                issue=k,
                repo=p,
                dataset=r["dataset"],
                hit=r["hit"],
                report_epoch=clock,
                parent_epoch=before,
                fix_epoch=after,
                report_ancestor=at,
                parent=parent,
                fix=pair["fix"],
                targets=len(data["gold"]),
                **{
                    s: c[s]
                    for s in ("unchanged", "shifted", "different", "absent", "unknown")
                },
            )
        )
    save("drift", out)


def summarize():
    rows = read("drift")
    previous = by_key("through-six")
    result = []
    for group in ("study", "independent"):
        data = [r for r in rows if (r["dataset"] == "study") == (group == "study")]
        for row in data:
            for field in (
                "report_epoch",
                "parent_epoch",
                "fix_epoch",
                "targets",
                "unchanged",
                "shifted",
                "different",
                "absent",
                "unknown",
            ):
                row[field] = int(row[field])
        for name, subset in [
            ("all", data),
            ("single", [r for r in data if r["targets"] == 1]),
            (
                "single_outside",
                [
                    r
                    for r in data
                    if r["targets"] == 1
                    and int(previous.get(r["issue"], {}).get("outside", 0))
                ]
                if group == "independent"
                else [],
            ),
            (
                "parent_before",
                [r for r in data if r["parent_epoch"] <= r["report_epoch"]],
            ),
            (
                "parent_later",
                [r for r in data if r["parent_epoch"] > r["report_epoch"]],
            ),
            ("fix_before", [r for r in data if r["fix_epoch"] < r["report_epoch"]]),
            (
                "lag_365d",
                [r for r in data if r["fix_epoch"] - r["report_epoch"] >= 365 * 86400],
            ),
            ("no_target", [r for r in data if not r["targets"]]),
            ("unknown", [r for r in data if r["unknown"]]),
            (
                "all_match",
                [
                    r
                    for r in data
                    if r["targets"] and r["unchanged"] + r["shifted"] == r["targets"]
                ],
            ),
            (
                "partial",
                [r for r in data if 0 < r["unchanged"] + r["shifted"] < r["targets"]],
            ),
            (
                "none_match",
                [
                    r
                    for r in data
                    if r["targets"]
                    and not (r["unknown"] + r["unchanged"] + r["shifted"])
                ],
            ),
        ]:
            if name == "single_outside" and group == "study":
                continue
            result.append(
                dict(
                    group=group,
                    subset=name,
                    cases=len(subset),
                    hit=sum(int(r["hit"]) for r in subset)
                    if group == "independent"
                    else "",
                    **{
                        s: sum(r[s] for r in subset)
                        for s in (
                            "targets",
                            "unchanged",
                            "shifted",
                            "different",
                            "absent",
                            "unknown",
                        )
                    },
                )
            )
    save("drift-summary", result)


if __name__ == "__main__":
    import sys

    if "summarize" not in sys.argv:
        scan()
    summarize()
