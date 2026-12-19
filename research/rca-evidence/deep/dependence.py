"""Exploratory paired sign-flips, with dependence at the template or project level."""

import csv
from collections import Counter, defaultdict
from pathlib import Path


def read(path):
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def exact(groups):
    # Conditional on absolute effects, enumerate possible sums counting multiplicities.
    dist = Counter({0: 1})
    for val in groups:
        if val:
            next_dist = Counter()
            for prev, count in dist.items():
                next_dist[prev + val] += count
                next_dist[prev - val] += count
            dist = next_dist
    threshold = abs(sum(groups))
    return sum(c for s, c in dist.items() if abs(s) >= threshold) / sum(dist.values())


def components(rows, key):
    """Transitive closure of shared, unambiguous symptoms. Keep unknowns separate."""
    parent = {r["issue"]: r["issue"] for r in rows}

    def find(k):
        while parent[k] != k:
            parent[k] = parent[parent[k]]
            k = parent[k]
        return k

    seen = {}
    for path in ["fingerprint.csv", "fresh/fingerprint.csv"]:
        for r in read(path):
            k = r["issue"]
            if k in parent and r[key]:
                other = seen.setdefault((r["repo"], r[key]), k)
                parent[find(k)] = find(other)
    return {k: find(k) for k in parent}


def compare(rows, group_keys, a, b, cutoff):
    def hit(r, field):
        return int(0 < int(r[field]) <= cutoff)

    change = {r["issue"]: hit(r, b) - hit(r, a) for r in rows}
    print(a, b, cutoff, sum(hit(r, a) for r in rows), sum(hit(r, b) for r in rows))
    for label, key in group_keys.items():
        bags = Counter()
        for k, delta in change.items():
            bags[key[k]] += delta
        vals = list(bags.values())
        print(
            label,
            len(vals),
            max(Counter(key.values()).values()),
            sum(x > 0 for x in vals),
            sum(x < 0 for x in vals),
            min(vals),
            max(vals),
            f"{exact(vals):.6g}",
        )
        if label == "project":
            print("  net by project", dict(sorted(bags.items())))
            print("  net excluding hbase", sum(vals) - bags["hbase"])


def report():
    rows = read("ablation.csv")
    assert len(rows) == len({r["issue"] for r in rows}) == 2060
    names = {r["issue"]: r for r in read("audit/names.csv")}
    assert set(names) == {r["issue"] for r in rows}
    for r in rows:
        other = names[r["issue"]]
        for k in ["location", "calls"]:
            assert other[k] == r[k]
        r.update(other)
    groups = {
        "issue": {r["issue"]: r["issue"] for r in rows},
        **{k: components(rows, k) for k in ["exact", "site", "phrase"]},
        "project": {r["issue"]: r["repo"] for r in rows},
    }
    print("A B cutoff hitsA hitsB")
    print(
        "cluster_type count max_size positive negative min_delta max_delta sign_flip_p"
    )
    for a, b in [
        ("location", "sources"),
        ("location", "onehop"),
        ("location", "calls"),
        ("location32", "calls32"),
        ("location32", "calls"),
    ]:
        compare(rows, groups, a, b, 10)
        compare(rows, groups, a, b, 1)


if __name__ == "__main__":
    report()
