"""Paired changes with project-level uncertainty. Standard library only."""

import argparse
import csv
import math
import random
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean

from rescue import PINS
from verify import read


def save(path, rows):
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rows[0].keys(), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def binomial(a, b):
    n = a + b
    return min(1.0, sum(math.comb(n, k) for k in range(min(a, b) + 1)) * 2 / (2**n))


def signflip(d):
    mass = Counter({0: 1})
    for x in d:
        updated = Counter()
        for v, count in mass.items():
            updated[v - x] += count
            updated[v + x] += count
        mass = updated
    assert sum(mass.values()) == 2 ** len(d)
    return sum(cnt for v, cnt in mass.items() if abs(v) >= abs(sum(d))) / 2 ** len(d)


def pct(v, q):
    ix = (len(v) - 1) * q
    i = int(ix)
    return v[i] + (ix - i) * (v[min(i + 1, len(v) - 1)] - v[i])


def paired(records, repeats=20000):
    # records are (project, reference, intervention)
    bucket = defaultdict(list)
    for project, a, b in records:
        bucket[project].append(b - a)
    names = sorted(bucket)
    n = len(names)
    sizes = [len(bucket[k]) for k in names]
    sums = [sum(bucket[k]) for k in names]
    rng = random.Random("paired-projects-v1")
    diff = sum(sums)
    if all(x == 0 for x in sums):
        replicates = [0, 0]
    else:
        replicates = []
        for _ in range(repeats):
            indices = rng.choices(range(n), k=n)
            replicates.append(
                sum(sums[i] for i in indices) / sum(sizes[i] for i in indices)
            )
        replicates.sort()
    leave = [
        (diff - x) / (len(records) - s)
        for x, s in zip(sums, sizes, strict=True)
        if s < len(records)
    ]
    binary = all(isinstance(a, int) and isinstance(b, int) for _, a, b in records)
    pos = sum(a < b for _, a, b in records)
    neg = sum(a > b for _, a, b in records)
    return {
        "n": len(records),
        "projects": n,
        "before": sum(a for _, a, b in records),
        "after": sum(b for _, a, b in records),
        "gain": pos,
        "loss": neg,
        "delta": diff / len(records),
        "macro": mean(x / s for x, s in zip(sums, sizes, strict=True)),
        "plus_projects": sum(x > 0 for x in sums),
        "minus_projects": sum(x < 0 for x in sums),
        "lower": pct(replicates, 0.025),
        "upper": pct(replicates, 0.975),
        "omit_min": min(leave, default=""),
        "omit_max": max(leave, default=""),
        "p_pair": binomial(pos, neg) if binary else "",
        "p_project": signflip(sums) if binary else "",
    }


def value(r, metric, mode):
    if metric == "mapped":
        return int(int(r["gold_mapped"]) > 0)
    if metric == "reached":
        return int(int(r[mode + "_targets"]) > 0)
    if metric == "in_pool":
        return int(int(r[mode + "_eligible"]) > 0)
    q = int(r[mode])
    if metric == "first":
        return int(q == 1)
    if metric == "top10":
        return int(1 <= q <= 10)
    assert metric == "mrr30"
    return 1.0 / q if 0 < q <= 30 else 0.0


def compare(by, group):
    tests = []

    def pair(metric, old, om, new="all", nm="receiver", drop=""):
        data = [
            (
                trio["all"]["repo"],
                value(trio[old], metric, om),
                value(trio[new], metric, nm),
            )
            for key, trio in sorted(by.items())
            if key not in drop.split("|")
        ]
        tests.append(
            dict(
                cohort=group,
                endpoint=metric,
                reference=old + "." + om,
                intervention=new + "." + nm,
                omitted=drop,
                **paired(data),
            )
        )

    pair("mapped", "selected", "receiver")
    for metric in ("reached", "in_pool"):
        for om in ("values", "receiver", "bothcall"):
            pair(metric, "selected", om, nm=om)
        for om in ("values", "log", "wide", "bothcall"):
            pair(metric, "all", om)
        pair(metric, "production", "receiver")
    for metric in ("first", "top10", "mrr30"):
        pair(metric, "selected", "receiver")
        pair(metric, "production", "receiver")
        for om in ("receiver", "values", "log", "bothcall", "shuffle", "hard"):
            pair(metric, "all", "baseline", nm=om)
        exclude = "|".join(sorted(by.keys() & PINS.keys()))
        if exclude:
            pair(metric, "selected", "receiver", drop=exclude)
            pair(metric, "all", "baseline", drop=exclude)
    return tests


def gates(by):
    for k, trio in sorted(by.items()):
        r = trio["all"]
        present, mapped, route = map(
            int, (r["eligible"], r["eligible_mapped"], r["receiver_eligible"])
        )
        assert int(r["gold"]) >= present >= mapped >= route
        hit = value(r, "top10", "receiver")
        before = value(r, "top10", "baseline")
        stage = (
            "reachable"
            if route
            else "no_route"
            if mapped
            else "no_mapping"
            if present
            else "outside_pool"
        )
        yield {
            "issue": k,
            "repo": r["repo"],
            "stage": stage,
            "hit": hit,
            "baseline_hit": before,
            "change": hit - before,
            "hard_hit": value(r, "top10", "hard"),
            "label_mapped": int(int(r["gold_mapped"]) > 0),
            "label_reached": int(int(r["receiver_targets"]) > 0),
            "selected_reached": value(trio["selected"], "reached", "receiver"),
            "production_reached": value(trio["production"], "reached", "receiver"),
            "all_reached": value(r, "reached", "receiver"),
            "any_call": value(r, "reached", "bothcall"),
            "rank_baseline": r["baseline"],
            "rank_receiver": r["receiver"],
            "issues_pool": r["pool"],
            "reachable_pool": r["receiver_pool"],
        }


def run(folder, group):
    rr = read(folder / (group + "-ranks.csv"))
    by = defaultdict(dict)
    for r in rr:
        by[r["issue"]][r["scope"]] = r
    assert len(rr) == 3 * len(by) and all(
        set(t) == {"selected", "production", "all"} for t in by.values()
    )
    checks = compare(by, group)
    records = list(gates(by))
    save(folder / (group + "-contrasts.csv"), checks)
    save(folder / (group + "-gates.csv"), records)
    projects = []
    for repo in sorted({r["repo"] for r in records}):
        rows = [r for r in records if r["repo"] == repo]
        projects.append(
            dict(
                repo=repo,
                n=len(rows),
                **{
                    name: sum(r["stage"] == name for r in rows)
                    for name in ("outside_pool", "no_mapping", "no_route", "reachable")
                },
                **{
                    name: sum(r[name] for r in rows)
                    for name in (
                        "baseline_hit",
                        "hit",
                        "hard_hit",
                        "selected_reached",
                        "production_reached",
                        "all_reached",
                        "any_call",
                    )
                },
                gain=sum(r["change"] > 0 for r in rows),
                loss=sum(r["change"] < 0 for r in rows),
            )
        )
    save(folder / (group + "-projects.csv"), projects)
    print(
        group, len(by), len(projects), "projects", Counter(r["stage"] for r in records)
    )
    for t in checks:
        if (
            t["endpoint"] in ("mapped", "reached", "top10")
            and t["reference"] in ("selected.receiver", "all.baseline")
            and t["intervention"] in ("all.receiver", "all.hard")
            and not t["omitted"]
        ):
            print(
                t["endpoint"],
                t["reference"],
                t["intervention"],
                [
                    round(t[k], 5)
                    for k in (
                        "before",
                        "after",
                        "gain",
                        "loss",
                        "delta",
                        "lower",
                        "upper",
                        "p_project",
                    )
                ],
            )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("group")
    p.add_argument("--folder", type=Path, default=Path("results"))
    args = p.parse_args()
    run(args.folder, args.group)
