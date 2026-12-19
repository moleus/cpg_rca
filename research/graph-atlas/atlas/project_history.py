"""Replay pre-report Git history against the frozen method inventory."""

import bisect
import csv
import gzip
import lzma
import math
import os
import re
import subprocess
import sys
from collections import Counter, defaultdict
from itertools import groupby
from pathlib import Path

day = 86400
wave = os.environ.get("ATLAS_INTAKE", "ninth")
expected = {"ninth": 215, "tenth": 180}[wave]
folder = Path("whole/results") / wave


def table(path):
    with open(path, newline="") as stream:
        rows = list(csv.DictReader(stream))
    data = {r["issue"]: r for r in rows}
    assert len(data) == len(rows)
    return data


def git(repo, *args):
    return subprocess.check_output(
        ["git", "--no-replace-objects", "-C", repo, *args],
        env=dict(os.environ, GIT_NO_LAZY_FETCH="1", LC_ALL="C"),
    )


def trees(repo, ref):
    out = {}
    for item in git(repo, "ls-tree", "-rz", ref).split(b"\0"):
        if item.endswith(b".java"):
            hdr, name = item.split(b"\t", 1)
            assert name not in out
            out[name] = hdr.split()[-1]
    return out


def commits(raw, clock):
    seen = set()
    for block in raw.split(b"\x01")[1:]:
        hdr, names = block.split(b"\0", 1)
        sha, stamp = hdr.split()
        assert re.fullmatch(rb"[0-9a-f]{40}", sha) and sha not in seen
        seen.add(sha)
        age = clock - int(stamp)
        if not 0 < age <= 365 * day:
            continue
        paths = {v.decode() for v in names.removeprefix(b"\n").split(b"\0") if v}
        assert all(p.endswith(".java") and "\n" not in p for p in paths)
        if paths:
            yield age, paths


def spans(raw, stable):
    current = None
    changed = defaultdict(list)
    excluded = 0
    for line in raw.split(b"\n"):
        if line.startswith(b"diff --git "):
            path = re.fullmatch(rb"diff --git a/(.+\.java) b/\1", line)
            if not path:
                excluded += 1
            current = path[1].decode() if path and path[1] in stable else None
        elif current and line.startswith(b"@@ "):
            hit = re.match(rb"@@ -[0-9]+(?:,[0-9]+)? \+([0-9]+)(?:,([0-9]+))? @@", line)
            assert hit, line[:80]
            start, n = int(hit[1]), int(hit[2] or 1)
            if n:
                changed[current].append((start, start + n - 1))
    return changed, excluded


def history(repo, row, parent):
    end = row["report_ancestor"]
    clock = int(row["report_epoch"])
    assert re.fullmatch(r"[a-f0-9]{40}", end)
    assert git(repo, "rev-parse", "--is-shallow-repository").strip() == b"false"
    actual = git(repo, "rev-list", "--first-parent", "-1", f"--before=@{clock}", parent)
    assert actual.decode().strip() == end
    epoch = int(git(repo, "show", "-s", "--format=%ct", end))
    assert epoch == int(row["ancestor_epoch"]) <= clock
    if epoch >= clock:
        return [], {}, 0, 0, 0
    before = (
        git(
            repo,
            "rev-list",
            "--first-parent",
            "-1",
            f"--before=@{clock - 90 * day}",
            end,
        )
        .decode()
        .strip()
    )
    changes = list(
        commits(
            git(
                repo,
                "log",
                "--first-parent",
                "--diff-merges=first-parent",
                "--no-renames",
                "--format=%x01%H %ct",
                "--name-only",
                "-z",
                f"--since-as-filter=@{clock - 365 * day - 1}",
                end,
                "--",
                "*.java",
            ),
            clock,
        )
    )
    if not before or before == end:
        return changes, {}, 0, 0, 0
    assert int(git(repo, "show", "-s", "--format=%ct", before)) <= clock - 90 * day
    old, now = trees(repo, end), trees(repo, parent)
    stable = {p for p, sha in old.items() if now.get(p) == sha}
    ranges, excluded = spans(
        git(
            repo,
            "diff",
            "--no-color",
            "--no-ext-diff",
            "--no-textconv",
            "--no-renames",
            "--src-prefix=a/",
            "--dst-prefix=b/",
            "-U0",
            before,
            end,
            "--",
            "*.java",
        ),
        stable,
    )
    return changes, ranges, len(stable), excluded, 1


def support(changes, roots):
    recent, linked = Counter(), Counter()
    for age, paths in changes:
        amount = 2 ** (-age / (90 * day)) / math.sqrt(len(paths))
        for p in paths:
            recent[p] += amount
            if (paths & roots) - {p}:
                linked[p] += amount
    return recent, linked


def scores(rows, changes, ranges):
    methods = []
    anchors = set()
    for name, prod, prior, role in rows:
        path, span = name.rsplit(":", 1)
        a, b = map(int, span.split(" ", 1)[0].split("-"))
        if role:
            anchors.add(path)
        methods.append((path, a, b, prod and not role, prior))
    recent, linked = support(changes, anchors)
    ordered = sorted(row[-1] for row in methods)
    rankers = defaultdict(list)
    visibility = []
    for path, a, b, allowed, prior in methods:
        position = len(rows) - bisect.bisect_left(ordered, prior)
        base = 1 / (10 + position)
        edit = int(allowed and any(x <= b and y >= a for x, y in ranges.get(path, ())))
        freq = recent[path] if allowed else 0
        link = linked[path] if allowed else 0
        visibility.append((int(freq > 0), int(link > 0), edit))
        rankers["initialized"].append(prior)
        rankers["activity"].append(base + 0.035 * freq / (1 + freq))
        rankers["joint"].append(base + 0.035 * link / (1 + link))
        rankers["changed"].append(base + 0.035 * edit)
        rankers["history"].append(base + 0.035 * (edit + link / (1 + link)))
    return rankers, visibility, len(anchors)


def evaluate(rows, labels, inputs, ref):
    counts = Counter(r[0] for r in rows)
    hit = [i for i, r in enumerate(rows) if r[0] in labels and counts[r[0]] == 1]
    changes, ranges, stable, excluded, window = inputs
    rankers, visibility, seeds = scores(rows, changes, ranges)
    result = {
        "pool": len(rows),
        "mapped": len(hit),
        "commits": len(changes),
        "roots": seeds,
        "window": window,
        "stable": stable,
        "unsupported_diff_headers": excluded,
    }
    for j, k in enumerate(("active", "linked", "edited")):
        result[k] = sum(v[j] for v in visibility)
        result[k + "_targets"] = sum(visibility[i][j] for i in hit)
    for k, values in rankers.items():
        best = max((values[i] for i in hit), default=math.inf)
        result[k] = sum(v >= best for v in values)
    for k in ("pool", "mapped", "initialized"):
        assert int(ref[k]) == result[k], (ref["issue"], k, result[k], ref[k])
    return result


def replay(root):
    version_set = "project" if wave == "ninth" else wave
    versions = table(f"results/{version_set}-versions.csv")
    cases = table(f"results/{wave}-census.csv")
    prior = table(folder / "prior-audit.csv")
    assert len(cases) == expected and cases.keys() == prior.keys()
    labels = defaultdict(set)
    with gzip.open(folder / "targets.tsv.gz", "rt") as f:
        for r in csv.DictReader(f, delimiter="\t"):
            labels[r["issue"]].add(r["method"])
    out = {}
    with lzma.open(folder / "methods.tsv.xz", "rt") as f:
        for key, group in groupby(
            csv.DictReader(f, delimiter="\t"), lambda r: r["issue"]
        ):
            case = cases[key]
            repo = case["repo"]
            assert (
                key not in out and versions[key]["repo"] == repo == prior[key]["repo"]
            )
            assert prior[key]["built"] == "1"
            rows = [
                (
                    r["method"],
                    int(r["production"]),
                    float(r["prior_score"] or 0),
                    int(r["prior_role"]),
                )
                for r in group
            ]
            state = history(root / wave / (repo + ".git"), versions[key], case["parent"])
            out[key] = dict(
                issue=key, repo=repo, **evaluate(rows, labels[key], state, prior[key])
            )
            if len(out) % 25 == 0:
                print(len(out), file=sys.stderr, flush=True)
    assert out.keys() == cases.keys()
    writer = csv.DictWriter(
        sys.stdout, fieldnames=next(iter(out.values())).keys(), lineterminator="\n"
    )
    writer.writeheader()
    writer.writerows(out[k] for k in cases)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    replay(Path(sys.argv[1]))
