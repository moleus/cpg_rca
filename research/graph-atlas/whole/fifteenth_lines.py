"""After evaluation only. Compare the first retained path point with old-side edit lines."""
import csv
import gzip
import hashlib
import os
import re
import subprocess
import sys
from collections import defaultdict
from functools import lru_cache
from pathlib import Path

from fourteenth_silence import save

ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT / "whole/results/fifteenth"
METHOD = re.compile(r"(.+\.java):(\d+)-(\d+) (.+)")
POINT = re.compile(r"\d+@(.+?\.java):(\d+)/")
HUNK = re.compile(rb"^@@ -(\d+)(?:,(\d+))? \+\d+(?:,\d+)? @@", re.M)


def old_lines(diff, low, high):
    assert 0 < low <= high
    old, additions = set(), set()
    for m in HUNK.finditer(diff):
        start, length = int(m[1]), int(m[2] or 1)
        if length:
            old.update(range(max(low, start), min(high+1, start+length)))
        elif low-1 <= start <= high:
            additions.add(start)
    return old, additions


@lru_cache(maxsize=None)
def change(directory, parent, fix, path):
    env = dict(os.environ, GIT_NO_REPLACE_OBJECTS="1", GIT_NO_LAZY_FETCH="1",
               GIT_LITERAL_PATHSPECS="1")
    cmd = ["git", "--git-dir=" + str(directory), "diff", "--diff-algorithm=myers",
           "--no-ext-diff", "--no-textconv", "--no-renames", "--unified=0",
           parent, fix, "--", path]
    diff = subprocess.check_output(cmd, env=env)
    assert HUNK.search(diff), (directory, path)
    return diff


def measure(row, diff):
    m = METHOD.fullmatch(row["method"])
    assert m
    low, high = map(int, m.group(2, 3))
    old, gaps = old_lines(diff, low, high)
    reach = int(row["steps"]) > 0
    start = None
    if reach:
        pt = POINT.match(row["points"].split(" | ")[0])
        assert pt and pt[1] == m[1] and row["matches"] == "1"
        start = int(pt[2])
        assert low <= start <= high
    return dict(
        **{k: row[k] for k in ("issue", "view", "mode", "primary", "method", "matches", "steps")},
        start=start, old_lines=len(old), insertion_sites=len(gaps),
        intersects=int(start in old),
        by_insertion=int(reach and any(start in (g, g+1) for g in gaps)),
        distance=min(abs(start-i) for i in old) if reach and old else None,
        diff_sha256=hashlib.sha256(diff).hexdigest(),
    )


def main(work, dest):
    assert __debug__
    with (ROOT / "results/fifteenth-pairs.csv").open() as f:
        pairs = {r["issue"]: r for r in csv.DictReader(f)}
    with gzip.open(FOLDER / "targets.tsv.gz", "rt") as f:
        targets = {(r["issue"], r["method"]) for r in csv.DictReader(f, delimiter="\t")}
    with (ROOT / "whole/results/transfer/cases.csv").open() as f:
        primary = {r["issue"] for r in csv.DictReader(f)}
    assert len(pairs) == 91 and len(targets) == 403 and len(primary) == 8
    seen = defaultdict(set)
    out = []
    with (FOLDER / "variable-census/paths.csv").open() as f:
        for r in csv.DictReader(f):
            issue = r["issue"]
            assert int(r["primary"]) == int(issue in primary)
            key = issue, r["method"]
            group = r["view"], r["mode"]
            assert key not in seen[group]
            seen[group].add(key)
            pin = pairs[issue]
            path = METHOD.fullmatch(r["method"])[1]
            diff = change(work / "fifteenth" / (pin["repo"] + ".git"),
                          pin["parent"], pin["fix"], path)
            out.append(measure(r, diff))
    assert set(seen) == {(v, m) for v in ("prior", "all") for m in ("values", "receiver")}
    assert all(items == targets for items in seen.values())
    summary = []
    for view, mode in sorted(seen):
        rows = [r for r in out if r["view"] == view and r["mode"] == mode]
        for group, n in (("intake", len(pairs)), ("primary", len(primary))):
            items = [r for r in rows if group == "intake" or int(r["primary"])]
            reached = [r for r in items if r["start"] is not None]
            item = dict(view=view, mode=mode, group=group, reports=n, edits=len(items))
            for name, subset in (
                ("reached", reached),
                ("with_old", [r for r in reached if r["old_lines"]]),
                ("intersects", [r for r in reached if r["intersects"]]),
                ("beside_insertion", [r for r in reached if r["by_insertion"]]),
            ):
                item[name] = len(subset)
                item[name + "_reports"] = len({r["issue"] for r in subset})
            summary.append(item)
    dest.mkdir(exist_ok=True, parents=True)
    save(dest / "locations.csv", out)
    save(dest / "summary.csv", summary)


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
