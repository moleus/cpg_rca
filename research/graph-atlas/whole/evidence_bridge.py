"""Reconcile peer indexes and audit file Top-10 changes with the repository as a block."""
import csv
import gzip
import hashlib
import re
import sys
from collections import Counter
from pathlib import Path

from fourteenth_silence import save
from fourteenth_tables import sign

PINS = {
    "quality/catalog.csv": "e60a9c129ddd7e41da05ffca324a6d9e1af97694658d94c199236cd80b95191a",
    "quality/excluded_frames.csv": "6fc33e38272da8d33722aa967457a2e71b0b866d8b39845050cdfdbdd43c07fd",
    "hard/catalogue.csv.gz": "749e5ab829a83235ffde6907c42d5fc268f95754c3d54589e1050220f48241ef",
    "quality/jira/ranks.csv": "879f14130f1b659a3f982bbdceaf4135a6f9798fc7120a8d3c7fbb9c49251587",
    "quality/jira/votes.csv": "11eb925ec57260aa2438db881a4f4df3269cb77cc198a9ad573abb798e77e061",
}


def read(root, rel, compound=False):
    f = root / rel
    assert hashlib.sha256(f.read_bytes()).hexdigest() == PINS[rel]
    with (gzip.open(f, "rt") if rel.endswith(".gz") else f.open()) as file:
        entries = list(csv.DictReader(file))
    index = {(r["issue"], r["view"]) if compound else r["issue"]: r for r in entries}
    assert len(entries) == len(index)
    return index


def changes(label, base, test, projects):
    delta = Counter()
    wins = losses = 0
    assert projects.keys() == base.keys() == test.keys()
    for k, project in projects.items():
        d = test[k] - base[k]
        delta[project] += d
        wins += int(d > 0)
        losses += int(d < 0)
    net = sum(delta.values())
    leave_out = [net - x for x in delta.values()]
    return dict(comparison=label, reports=len(projects), projects=len(delta),
                before=sum(base.values()), after=sum(test.values()), higher=wins, lower=losses,
                delta=net, delta_pp=round(100*net/len(projects), 4),
                positives=sum(x > 0 for x in delta.values()),
                negatives=sum(x < 0 for x in delta.values()),
                min_without_one=min(leave_out), max_without_one=max(leave_out),
                p_project=sign(delta), **{k: delta[k] for k in sorted(delta)})


def main(root, out):
    assert __debug__
    small = read(root, "quality/catalog.csv")
    extra = read(root, "quality/excluded_frames.csv")
    full = read(root, "hard/catalogue.csv.gz")
    assert [len(t) for t in (small, extra, full)] == [5165, 3676, 9066]
    assert not small.keys() & extra.keys()
    for k, r in {**small, **extra}.items():
        assert all(full[k][col] == r[col] for col in ("repo", "fix", "parent"))
    assert all(re.fullmatch(r"[a-f0-9]{40}", x[col]) for x in full.values() for col in ("parent", "fix"))
    assert len({x["fix"] for x in full.values()}) == len(full)
    assert all((k in extra) == (r["signal"] == "frames_only") for k, r in full.items())
    groups = {"original": small.keys(), "frames_only": extra.keys(),
              "addition": full.keys() - small.keys() - extra.keys(), "union": full.keys()}
    counts = []
    for group, keys in groups.items():
        rows = [full[k] for k in keys]
        counts.append(dict(group=group, issues=len(keys), projects=len({r["repo"] for r in rows}),
                           hive=sum(k.startswith("HIVE-") for k in keys),
                           accepted=sum(int(r["events"]) > 0 for r in rows),
                           frames=sum(int(r["frames"]) > 0 for r in rows)))
    ranks = read(root, "quality/jira/ranks.csv")
    vote = read(root, "quality/jira/votes.csv", True)
    projects = {k: r["repo"] for k, r in ranks.items() if r["split"] in ("fresh", "test")}
    assert len(projects) == 2060 and len(set(projects.values())) == 8
    views = ("selected", "plus_throw", "plus_frame", "diagnostic")
    assert vote.keys() == {(k, view) for k in projects for view in views}
    for (k, view), r in vote.items():
        assert r["repo"] == projects[k] == small[k]["repo"]
        assert r["split"] == ranks[k]["split"] and r["bm25"] == ranks[k][view]

    def hits(view, tag):
        return {k: int(0 < int(vote[k, view][tag]) <= 10) for k in projects}

    def gap(view, tag):
        a, b = hits(view, "bm25"), hits(view, tag)
        return {k: b[k] - a[k] for k in projects}

    comparisons = []
    for view in ("first", "uncapped", "plus_throw", "plus_frame", "diagnostic", "sham"):
        variant = {k: int(0 < int(ranks[k][view]) <= 10) for k in projects}
        comparisons.append(changes("text/" + view, hits("selected", "bm25"), variant, projects))
    for view in views:
        for tag in ("anchor", "caller", "flow", "nearest"):
            comparisons.append(changes(view + "/" + tag, hits(view, "bm25"), hits(view, tag), projects))
        comparisons.append(changes(view + "/caller_vs_anchor", hits(view, "anchor"), hits(view, "caller"), projects))
    for tag in ("anchor", "caller", "flow", "nearest"):
        comparisons.append(changes("gap/" + tag, gap("selected", tag), gap("diagnostic", tag), projects))
    out.mkdir(exist_ok=True, parents=True)
    save(out / "catalogues.csv", counts)
    save(out / "file-effects.csv", comparisons)


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
