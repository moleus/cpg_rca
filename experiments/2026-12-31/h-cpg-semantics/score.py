"""Join a frozen static ranking to two independent kinds of observation."""
import csv
import json
from pathlib import Path
import sys
from collections import defaultdict
from candidates import K, POLICIES


def read_tsv(path):
    with path.open(newline="") as src:
        return list(csv.DictReader(src, delimiter="\t"))


def counts(rows):
    # Micro counts of distinct (site, target) pairs and macro counts of sites.
    return dict(sites=len(rows), covered=sum(bool(p) for p, _ in rows),
                ambiguous=sum(len(p) > 1 for p, _ in rows),
                any_hit=sum(bool(p & y) for p, y in rows),
                exact=sum(p == y for p, y in rows),
                predicted=sum(len(p) for p, _ in rows),
                expected=sum(len(y) for _, y in rows),
                matched=sum(len(p & y) for p, y in rows))


def delta(left, right):
    assert [y for _, y in left] == [y for _, y in right]
    wins = losses = gained = lost = 0
    for (a, y), (b, _) in zip(left, right):
        wins += len(b & y) > len(a & y)
        losses += len(b & y) < len(a & y)
        gained += len((b - a) & y)
        lost += len((a - b) & y)
    return dict(sites_won=wins, sites_lost=losses, sites_tied=len(left)-wins-losses,
                pairs_gained=gained, pairs_lost=lost)


def score(root):
    graph = json.loads((root / "graph.json").read_text())
    pools = json.loads((root / "pools.json").read_text())
    ids = {str(n): line.split("// @")[1].strip()
           for n, line in enumerate(Path("fixture/Calls.java").read_text().splitlines(), 1)
           if "// @" in line}
    nodes = {str(s["line"]): s for s in graph["sites"]}
    decl = read_tsv(root / "javac.tsv")
    labels = {row["line"]: row for row in decl}
    assert ids.keys() == nodes.keys() == labels.keys()
    assert len(set(ids.values())) == len(ids) == len(decl) == len(graph["sites"])
    assert all(s["kind"] == labels[i]["kind"] for i, s in nodes.items())
    calls = [i for i in ids if nodes[i]["kind"] == "CALL"]
    refs = [i for i in ids if nodes[i]["kind"] == "METHOD_REF"]
    assert set(pools) == set(calls)
    observations = read_tsv(root / "observed.tsv")
    observed = defaultdict(set)
    for row in observations:
        observed[row["site"]].add(row["body"])
    assert set(observed) == {ids[i] for i in calls}

    summary = {"budget": K, "executions": len(observations)}
    for kind, group in (("CALL", calls), ("METHOD_REF", refs)):
        gold = {i: {labels[i]["declaration"]} for i in group}
        summary[kind + "_vs_javac"] = {
            "field": counts([({nodes[i]["full"]}, gold[i]) for i in group]),
            "edges": counts([(set(nodes[i]["edges"]), gold[i]) for i in group]),
        }

    def rows(group, policy, cap):
        return [(set(pools[i][policy][:cap]), observed[ids[i]]) for i in group]

    sam = [i for i in calls if ids[i].startswith("sam_")]
    ordinary = [i for i in calls if i not in sam]
    for scope, group in (("ordinary", ordinary), ("sam", sam), ("all", calls)):
        report = {"raw_edges": counts([(set(nodes[i]["edges"]), observed[ids[i]]) for i in group])}
        capped = {key: rows(group, key, K) for key in POLICIES}
        for key, pairs in capped.items():
            report[key] = counts(pairs)
            report[key]["matched_before_cap"] = counts(rows(group, key, None))["matched"]
        for a, b in [*zip(POLICIES, POLICIES[1:]), ("fullname", "local")]:
            report[a + "_to_" + b] = delta(capped[a], capped[b])
        summary[scope] = report

    with (root / "paired.tsv").open("w") as out:
        print("site", "line", "observed", *POLICIES, sep="\t", file=out)
        for i in calls:
            gold = observed[ids[i]]
            cells = []
            for key in POLICIES:
                pred = set(pools[i][key][:K])
                cells.append(f"{len(pred & gold)}/{len(pred)}")
            print(ids[i], i, len(gold), *cells, sep="\t", file=out)
    (root / "metrics.json").write_text(json.dumps(summary, indent=2) + "\n")
    return summary


if __name__ == "__main__":
    score(Path(sys.argv[1]))
