"""Diagnostic only. Split losses at prefix recognition and method matching."""

import csv
import gzip
import json
import os
import subprocess
import sys
from pathlib import Path

from .fresh import build
from .ninth import descriptions, dest, pairs, repos, wave, write_csv

BASE = Path("whole/results/seventeenth")
LIMITS = (64, 128, 512)


def tail(line, n):
    """Assume externally known severity and keep the end inside the same budget."""
    if len(line) <= n:
        return line
    label = build.LEVEL.search(line[:180]).group() + " "
    assert len(label) < n
    result = label + line[-(n - len(label)):]
    assert len(result) == n
    return result


def compare(lines, limit, match, base):
    survivors = [x for x in lines if list(build.lines(x[:limit]))]
    kept = match(survivors)
    prefix = match([x[:limit] for x in survivors])
    suffix = match([tail(x, limit) for x in lines])
    assert kept <= base
    return dict(limit=limit, lines=len(lines), accepted=len(survivors), baseline=len(base),
                kept=len(kept), prefix=len(prefix), prefix_lost=len(base - prefix),
                prefix_new=len(prefix - base), suffix=len(suffix), suffix_lost=len(base - suffix),
                suffix_new=len(suffix - base), suffix_original=len(base & suffix),
                restored=len((base - prefix) & suffix), sacrificed=len((base & prefix) - suffix))


def project(repo, scratch):
    from .diagnose import anchors
    from .typed import base, sg, tree

    assert repo in repos
    fields = descriptions()
    os.chdir(base)
    graph = sg.Net(repo)
    rows = []
    for key, pin in pairs.items():
        if pin["repo"] != repo:
            continue
        graph.update(tree(pin["parent"]))
        saved = json.loads(gzip.decompress((dest / "roots" / (key + ".gz")).read_bytes()))
        cache = {}

        def match(lines):
            key = tuple(lines)
            if key not in cache:
                cache[key] = set(anchors(graph, lines, None))
            return cache[key]

        logs = list(build.lines(fields[key]))
        baseline = match(logs)
        assert logs and baseline == set(saved["anchors"])
        for n in LIMITS:
            row = compare(logs, n, match, baseline)
            rows.append(dict(issue=key, repo=repo, **row))
    write_csv(scratch / (repo + ".csv"), rows)


def combined(scratch):
    scratch.mkdir(exist_ok=True, parents=True)
    records = []
    for repo in repos:
        subprocess.run([sys.executable, "-Bm", "atlas.seventeenth_recognition",
                        sys.argv[1], repo, str(scratch)], check=True)
        with (scratch / (repo + ".csv")).open() as f:
            records.extend(csv.DictReader(f))
    with (BASE / "observations.csv").open() as f:
        obs = {r["issue"]: r for r in csv.DictReader(f)}
    assert len(records) == len(obs) * len(LIMITS) == 243
    assert {(r["issue"], int(r["limit"])) for r in records} == {
        (k, n) for k in obs for n in LIMITS}
    for r in records:
        x = obs[r["issue"]]
        assert r["lines"] == x["recognized"] and r["baseline"] == x["anchors"]
        for suffix in ("", "_lost", "_new"):
            assert r["prefix" + suffix] == x["limit" + r["limit"] + suffix]
    write_csv(scratch / "recognition.csv", records)
    print("verified", len(records), "matched controls")


if __name__ == "__main__":
    assert __debug__ and wave == "seventeenth"
    if len(sys.argv) == 4:
        project(sys.argv[2], Path(sys.argv[3]).resolve())
    else:
        combined(Path(sys.argv[2]).resolve())
