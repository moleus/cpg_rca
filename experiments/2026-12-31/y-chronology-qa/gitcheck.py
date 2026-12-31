"""Commit provenance. Use full commit metadata, fetch just the necessary Java files."""
from collections import defaultdict
from bisect import bisect_left
import re
import subprocess

from audit import check, git
from methods import changed, spans
from sources import github, source

PINS = {"jhy/jsoup": "d90d57521d931db7bf7ee464a4c0a1a9293db088",
        "ben-manes/caffeine": "061f82c4baaf07f0469139e81fccb61800d626b2"}


def ancestor(db, older, newer):
    rc = subprocess.run(["git", "-C", str(db), "merge-base", "--is-ancestor", older, newer]).returncode
    check(rc in (0, 1), "unresolved Git history")
    return rc == 0


def parent_and_clocks(db, fix):
    parent, author, commit = git(db, "show", "-s", "--format=%P %at %ct", fix).decode().split()
    return parent, int(author), int(commit)


def modified(repo, fix, parent):
    commit = github(repo, "commits/" + fix)
    check(commit["sha"] == fix and [p["sha"] for p in commit["parents"]] == [parent]
          and len(commit["files"]) < 300, "GitHub commit/parent mismatch")
    for f in commit["files"]:
        path = f["filename"]
        if "src/main/java/" in path and path.endswith(".java"):
            check(f["status"] == "modified", "unexpected production change")
            yield path


def method_changes(repo, path, parent, fix, old):
    """Check executable edits against the old file at the same path."""
    before = source(repo, parent, path)
    after = source(repo, fix, path)
    edits = changed(before, before.splitlines(), after.splitlines())
    earlier = list(spans(old))
    exact = {m for m in edits if sum(m.key() == s.key() and m.lines == s.lines for s in earlier) == 1}
    return edits, exact, before, after


def snapshot_index(db, pin):
    latest = {}
    refs = defaultdict(list)
    raw = git(db, "log", "--reverse", "--topo-order", "-z", "--format=%H %at %ct %P%n%B", pin)
    for entry in raw.decode("utf8", "replace").rstrip("\0").split("\0"):
        header, _, text = entry.partition("\n")
        sha, a, c, *parents = header.split()
        latest[sha] = max(int(a), int(c), *(latest[p] for p in parents))
        ids = set(map(int, re.findall(r"(?:#|/issues/)(\d+)\b", text)))
        if len(parents) != 1 or len(ids) != 1 or re.search(r"(?i)\brevert", text):
            continue
        if re.search(r"(?i)\b(?:fix(?:es|ed|ing)?|clos(?:e[sd]?|ing)|resolv(?:e[sd]?|ing))\b|/issues/\d+", text):
            num = ids.pop()
            explicit = re.search(rf"(?i)\b(?:fix(?:es|ed)?|close[sd]?|resolve[sd]?)\s+#{num}\b", text)
            refs[num].append((sha, min(int(a), int(c)), bool(explicit)))
    chain = git(db, "rev-list", "--first-parent", "--reverse", pin).decode().splitlines()
    upper = [latest[c] for c in chain]
    check(upper == sorted(upper), "invalid topology")
    return chain, upper, refs


def bounds(t, u):
    check(abs(t-u) <= 10800, "opening timestamp disagreement")
    return min(t, u) - 10800, max(t, u) + 10800


def witnesses(index, events, limits):
    """Only the four rounded extrema. Never pick an arbitrary match."""
    matches = defaultdict(list)
    for e in events:
        chain, upper, refs = index[e["repo_name"]]
        links = refs.get(e["number"], [])
        if len(links) != 1:
            continue
        fix, earliest, explicit = links[0]
        t, u = int(e["t"]), int(e["u"])
        low, high = bounds(t, u)
        idx = bisect_left(upper, low)-1
        if idx < 0 or not explicit or earliest <= high:
            continue
        gaps = round((earliest-t)/86400, 3), round((t-upper[idx])/3600, 3)
        if all(lo <= x <= hi for x, (lo, hi) in zip(gaps, limits)):
            for axis, x in enumerate(gaps):
                if x in limits[axis]:
                    matches[axis, x].append(dict(e, snap=chain[idx], latest=upper[idx], fix=fix))
    check(len(matches) == 4 and all(len(v) == 1 for v in matches.values()), "ambiguous N extrema")
    rows = [v[0] for v in matches.values()]
    check(len({(r["repo_name"], r["number"]) for r in rows}) == 4, "overlapping extrema")
    return rows
