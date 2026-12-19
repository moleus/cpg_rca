"""Historical file priors and co-change. Work only with earlier reachable fixes."""

import bisect
import csv
import math
import subprocess
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

from build import HEADS, write
from evaluate import load, stats
from trees import cohort, read_tree


def prior(repo, root):
    rev = subprocess.check_output(
        [
            "git",
            "-C",
            str(root / repo),
            "rev-list",
            "--parents",
            "--timestamp",
            "--topo-order",
            "--reverse",
            HEADS[repo],
        ],
        text=True,
    )
    links = {
        r["fix"]: r["issue"]
        for r in csv.DictReader(open("links.csv"))
        if r["repo"] == repo and r["strict"] == "1"
    }
    ancestors = {}
    stamps = []
    bits = {}
    for line in rev.splitlines():
        stamp, sha, *parents = line.split()
        mask = 0
        for parent in parents:
            mask |= ancestors[parent]
        if sha in links:
            bit = 1 << len(bits)
            bits[links[sha]] = bit
            stamps.append((int(stamp), bit))
            mask |= bit
        ancestors[sha] = mask
    assert len(links) == len(bits)
    by_path = defaultdict(int)
    for r in csv.DictReader(open("targets.csv")):
        if r["issue"] in bits:
            by_path[r["path"]] |= bits[r["issue"]]
    stamps.sort()
    times = []
    prefix = [0]
    for stamp, bit in stamps:
        times.append(stamp)
        prefix.append(prefix[-1] | bit)
    return ancestors, bits, by_path, times, prefix


def create(root):
    days = {
        r["issue"]: int(
            datetime.fromisoformat(r["created"])
            .replace(tzinfo=timezone.utc)
            .timestamp()
        )
        for r in csv.DictReader(open("issues.csv"))
    }
    cases = {r["issue"]: r for r in cohort()}
    short = {key: rows for key, _, rows in load()}
    out = []
    for repo in HEADS:
        ancestors, bits, by_path, times, prefix = prior(repo, root)
        for key, row in cases.items():
            if row["repo"] != repo:
                continue
            cutoff = bisect.bisect_left(times, days[key])
            allowed = ancestors[row["parent"]] & prefix[cutoff]
            assert not (allowed & bits[key])
            paths = list(read_tree(root, row["parent"]))
            candidates = short[key]
            masks = {idx: by_path[paths[idx]] & allowed for idx in candidates}
            seeds = [i for i, r in candidates.items() if 0 < r[2] <= 5]
            for i, r in candidates.items():
                if not r[2]:
                    continue
                paired = 0
                for j in seeds:
                    if i != j:
                        paired |= masks[j]
                out.append(
                    dict(
                        issue=key,
                        index=i,
                        base=r[2],
                        static=r[7],
                        past=masks[i].bit_count(),
                        together=(masks[i] & paired).bit_count(),
                        hit=int(bool(by_path[paths[i]] & bits[key])),
                    )
                )
    write("history_features.csv", out)


def score():
    data = defaultdict(list)
    for r in csv.DictReader(open("history_features.csv")):
        data[r.pop("issue")].append({k: int(v) for k, v in r.items()})
    results = []
    for row in csv.DictReader(open("results.csv")):
        group = data[row["issue"]]
        result = {
            k: row[k] for k in ("issue", "repo", "candidates", "explicit", "bm25")
        }
        scores = defaultdict(list)
        for i, r in enumerate(group):
            b = 1 / (10 + r["base"])
            freq = math.log2(1 + r["past"])
            together = math.log2(1 + r["together"])
            control = math.log2(
                1 + group[(i + len(group) // 2) % len(group)]["together"]
            )
            static = 1 / (10 + (r["static"] or 31))
            scores["frequency"].append(b * (1 + 0.25 * freq))
            scores["together"].append(b * (1 + 0.25 * together))
            scores["combined"].append(b * (1 + 0.25 * freq + 0.25 * together))
            scores["permuted"].append(b * (1 + 0.25 * freq + 0.25 * control))
            scores["static_frequency"].append(static * (1 + 0.25 * freq))
        for name, values in scores.items():
            result[name] = min(
                (
                    sum(v >= values[i] for v in values)
                    for i, r in enumerate(group)
                    if r["hit"]
                ),
                default=0,
            )
        results.append(result)
    write("history_results.csv", results)
    stats(results, ["bm25", *scores])


if __name__ == "__main__":
    if len(sys.argv) > 1:
        create(Path(sys.argv[1]))
    score()
