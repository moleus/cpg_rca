"""Exact Top-10 probabilities and a conditional randomization within the same files."""

import argparse
import csv
import lzma
import math
from collections import Counter, defaultdict
from itertools import groupby, product
from pathlib import Path

from inference import paired, save
from verify import read, tsv


def miss(n, g, k):
    assert 0 <= g <= n and 0 <= k <= n
    return math.comb(n - g, k) / math.comb(n, k)


def conditional(sizes, correct, ahead, tie, free):
    """Average over the uniform boundary tie, then resample methods within selected files."""
    # The denominator counts ways to select the remaining slots from the tie.
    # The coefficient at j tracks no-hit mass over subsets of size j.
    mass = [1.0] + [0.0] * free
    for f in sorted(ahead.keys() | tie.keys()):
        fixed, available = ahead[f], tie[f]
        weights = [
            math.comb(available, j) * miss(sizes[f], correct[f], fixed + j)
            for j in range(min(free, available) + 1)
        ]
        mass = [
            sum(mass[i - j] * v for j, v in enumerate(weights) if i >= j)
            for i in range(free + 1)
        ]
    p = 1 - mass[free] / math.comb(sum(tie.values()), free)
    assert -1e-10 <= p <= 1 + 1e-10
    return min(1.0, max(0.0, p))


def evaluate(rows, idx, gold, ref):
    files = [r[2].rsplit(":", 1)[0] for r in rows]
    sizes = Counter(files)
    keys = Counter(r[2] for r in rows)
    hit = {i for i, r in enumerate(rows) if r[2] in gold and keys[r[2]] == 1}
    assert len(hit) == int(ref["mapped"]) and len(rows) == int(ref["pool"])
    correct = Counter(files[i] for i in hit)
    observed = {files[i] for i, r in enumerate(rows) if int(r[idx["prior_role"]])}
    pool = sum(sizes[f] for f in observed)
    opt = sum(correct[f] for f in observed)
    nearby = 1 - miss(pool, opt, min(10, pool))
    ranked = defaultdict(list)
    for i, r in enumerate(rows):
        d = int(r[idx["prior_receiver"]])
        if d > 0:
            ranked[d].append(i)
    reached = sum(map(len, ranked.values()))
    slots = min(10, reached)
    before = []
    tied = []
    for d, group in sorted(ranked.items()):
        if len(before) + len(group) >= slots:
            tied = group
            break
        before += group
    spare = slots - len(before)
    assert 0 <= spare <= len(tied)
    if hit.intersection(before):
        graph = 1.0
    else:
        graph = 1 - miss(len(tied), len(hit.intersection(tied)), spare)
    a = Counter(files[j] for j in before)
    b = Counter(files[j] for j in tied)
    placebo = conditional(sizes, correct, a, b, spare)
    direct = {i for i, r in enumerate(rows) if int(r[idx["prior_role"]])}
    role = 1 - miss(len(direct), len(direct & hit), min(10, len(direct)))
    later = 0.0
    left = 10
    for d, group in sorted(ranked.items()):
        indirect = set(group) - direct
        n = len(indirect)
        if hit & indirect:
            later = 1 - miss(n, len(hit & indirect), min(left, n))
            break
        left -= n
        if left <= 0:
            break
    return {
        "issue": ref["issue"],
        "repo": ref["repo"],
        "primary": int(ref["primary"]),
        "pool": len(rows),
        "targets": len(hit),
        "slots": slots,
        "tie": len(tied),
        "draw": spare,
        "files_before": len(a),
        "files_boundary": len(b),
        "random": 1 - miss(len(rows), len(hit), min(10, len(rows))),
        "same_budget": 1 - miss(len(rows), len(hit), slots),
        "root_files": nearby,
        "selected_files": placebo,
        "direct": role,
        "direct_targets": len(direct & hit),
        "indirect": later,
        "graph": graph,
    }


def main(folder):
    ref = {r["issue"]: r for r in read(folder / "prior-audit.csv")}
    gold = defaultdict(set)
    for r in tsv(folder / "targets.tsv.gz"):
        gold[r["issue"]].add(r["method"])
    out = []
    with lzma.open(folder / "methods.tsv.xz", "rt") as f:
        reader = csv.reader(f, delimiter="\t")
        idx = {k: i for i, k in enumerate(next(reader))}
        for k, it in groupby(reader, lambda r: r[0]):
            out.append(evaluate(list(it), idx, gold[k], ref[k]))
    assert len(out) == len(ref) == (215 if folder.name == "ninth" else 180)
    assert {r["issue"] for r in out} == ref.keys()
    if folder.name == "ninth":
        seen = {
            r["issue"]: r
            for r in tsv(folder / "factor-ranks.tsv.gz")
            if r["col"] == "15"
        }
        for r in out:
            for a, b in (("graph", "uniform10"), ("random", "random10")):
                assert abs(float(seen[r["issue"]][b]) - r[a]) < 1e-8, r["issue"]
    save(folder / "chance.csv", out)
    summary = []
    for group, rows in [
        ("primary", [r for r in out if r["primary"]]),
        ("intake", out),
        ("no_direct_label", [r for r in out if not r["direct_targets"]]),
        ("full_budget_primary", [r for r in out if r["primary"] and r["slots"] == 10]),
        (
            "primary_without_largest",
            [
                r
                for r in out
                if r["primary"]
                and r["repo"] != ("falcon" if folder.name == "tenth" else "zeppelin")
            ],
        ),
    ]:
        for control in (
            "random",
            "same_budget",
            "root_files",
            "selected_files",
            "direct",
            "indirect",
        ):
            projects = defaultdict(float)
            for r in rows:
                projects[r["repo"]] += r["graph"] - r[control]
            sums = list(projects.values())
            obs = abs(sum(sums))
            exact = sum(
                abs(sum(a * b for a, b in zip(sums, signs, strict=True))) >= obs - 1e-10
                for signs in product([-1, 1], repeat=len(sums))
            ) / (2 ** len(sums))
            summary.append(
                dict(
                    group=group,
                    control=control,
                    paired_project_p=exact,
                    **paired([(r["repo"], r[control], r["graph"]) for r in rows]),
                )
            )
    save(folder / "chance-summary.csv", summary)
    print("verified exact probabilities", len(out), folder)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--tenth", action="store_true")
    main(Path("results") / ("tenth" if p.parse_args().tenth else "ninth"))
