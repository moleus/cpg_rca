"""One row per ticket, worst ties. Missing evidence is zero. No tuning on test projects."""

import csv
import json
import math
import sys

from trees import read_tree

from inputs import BASE, TMP, cases, read, root, tree, write


def lexical(files):
    out = {}
    for file in files:
        with file.open() as stream:
            for row in csv.DictReader(stream, delimiter="\t"):
                k = row.pop("issue")
                assert k not in out
                out[k] = {
                    view: {
                        int(p): int(v)
                        for p, v in (s.split(":") for s in cell.split(",") if s)
                    }
                    for view, cell in row.items()
                }
    return out


def lexical_parent():
    return lexical([TMP / "first.tsv", TMP / "test.tsv"])


def first(ranks, indices):
    return min((ranks[i] for i in indices if ranks.get(i)), default=0)


def rank(values, truth):
    best = max((values.get(k, 0) for k in truth), default=0)
    if best <= 0:
        return 0
    return sum(v >= best for v in values.values())


def reciprocal(v, cut=30):
    n = int(v)
    return 1 / n if 1 <= n <= cut else 0


def exact(w, l):
    n = w + l
    if not n:
        return 1.0
    return min(1.0, sum(math.comb(n, i) for i in range(min(w, l) + 1)) / (1 << (n - 1)))


def hit(r, k, n=10):
    return 0 < int(r[k]) <= n


def paired(rows, a, b, n=10):
    wins = sum(hit(r, a, n) and not hit(r, b, n) for r in rows)
    lost = sum(hit(r, b, n) and not hit(r, a, n) for r in rows)
    return wins, lost, exact(wins, lost)


def display(rows, methods, base):
    print("n", len(rows), "method top1 top10 top30 mrr30 vs", base, "won lost p")
    if not rows:
        return
    for m in methods:
        w, l, p = paired(rows, m, base)
        print(
            m,
            *[sum(hit(r, m, n) for r in rows) for n in (1, 10, 30)],
            round(sum(reciprocal(r[m]) for r in rows) / len(rows), 4),
            w,
            l,
            format(p, ".5g"),
        )


def run(earlier=False):
    data = {x["issue"]: x for x in read(BASE / "cases.csv")}
    history = {x["issue"]: x for x in read("chronology.csv")}
    counts = {x["issue"]: x for x in read("event_counts.csv")}
    main = lexical_parent()
    if earlier:
        past = lexical(
            [
                TMP / "earlier" / repo / "ranks.tsv"
                for repo in ("hive", "hadoop", "hbase", "cassandra")
            ]
        )
        versions = {x["issue"]: x for x in read("earlier.csv")}
    out = []
    for c in cases():
        k = c["key"]
        x = data[k]
        gold = set(json.loads(x["paths"]))
        paths = tree(c)
        idx = [i for i, p in enumerate(paths) if p in gold]
        assert len(idx) == len(gold)
        row = {
            **counts[k],
            "chronology": history[k]["status"],
            "frames": x["frames"],
            "changed": x["java_files"],
        }
        row.update({name: first(scores, idx) for name, scores in main[k].items()})
        assert int(x["bm25"]) == row["full"], (k, x["bm25"], row["full"])
        if earlier:
            sha = versions[k]["earlier"]
            old = read_tree(root(c["repo"]), sha) if sha else {}
            oi = [i for i, p in enumerate(old) if p in gold]
            row.update(
                older=int(bool(sha)),
                path_available=int(bool(oi)),
                all_same=int(all(old.get(p) == paths[p] for p in gold)),
            )
            for name in ("full", "body", "opened", "before"):
                row["old_" + name] = first(past[k][name], oi) if sha else 0
        out.append(row)
    write("observations.csv", out)


def report(rows):
    for group in ("dev", "test"):
        sub = [r for r in rows if r["split"] == group]
        print(group)
        display(
            sub,
            [
                "full",
                "body",
                "header",
                "cls",
                "masked",
                "first",
                "last",
                "severe",
                "single_body",
                "error_only",
                "timed",
                "without_build",
            ],
            "full",
        )
        verified = [r for r in sub if r["chronology"] == "verified"]
        methods = ["full", "opened", "before"]
        if "old_full" in rows[0]:
            methods += ["old_full", "old_opened", "old_before"]
            print(
                "older/target available/unchanged",
                *[
                    sum(int(r[k]) for r in verified)
                    for k in ("older", "path_available", "all_same")
                ],
            )
        display(verified, methods, "full")
        print("multiple events")
        display(
            [r for r in sub if int(r["events"]) > 1],
            ["full", "first", "last", "severe"],
            "full",
        )


if __name__ == "__main__":
    if "--run" in sys.argv:
        run("--earlier" in sys.argv)
    report(read("observations.csv"))
