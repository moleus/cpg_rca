"""Tables from the results of check.py: python report.py RESULT.json ... The name of a file starts with the name of the graph."""

import collections
import json
import re
import sys
from pathlib import Path

KINDS = ("field", "static", "captured", "array", "collection", "text")


def middle(xs):
    xs = sorted(xs)
    return xs[len(xs) // 2] if xs else 0


def group(x):
    """Group of a lost pair by what the check itself can see."""
    if x["what"] in ("field", "static", "captured"):
        return x["why"].split(" [")[0]
    return x["why"]


def main():
    graphs = collections.defaultdict(list)
    for f in sys.argv[1:]:
        graphs[Path(f).name.split("-")[0]] += json.loads(Path(f).read_text())
    for graph, rs in graphs.items():
        report(graph, rs)


def report(graph, rs):
    ok = [r for r in rs if r["status"] == "ok"]
    print(f"\n##### graph {graph}: {len(ok)} bugs of {len(rs)}; left out: " + str(dict(collections.Counter(r["status"] for r in rs if r["status"] != "ok"))))
    for r in rs:
        if r["status"] != "ok":
            print("   ", r["name"], r["status"], r.get("error", "").strip().split("\n")[-1][:200])
    projects = collections.defaultdict(list)
    for r in ok:
        projects[r["name"].rsplit("-", 1)[0]].append(r)
    print("\nPart 1. Pairs of two methods: found of all, distinct over the bugs of a project")
    print(f"{'project':16s} bugs " + "".join(f"{k:>18s}" for k in KINDS) + f"{'lost':>8s} {'inside one method, lost':>26s}")
    total = collections.Counter()
    for p, xs in sorted(projects.items()):
        pairs = {}
        for r in xs:
            for k, good in r["data"]["distinct"].items():
                pairs[k] = pairs.get(k, True) and good
        c = collections.Counter()
        for k, good in pairs.items():
            what, inner = k.split(" ")[:2]
            c[what, inner] += 1
            c[what, inner, "lost"] += not good
        total += c
        print(row(p, len(xs), c))
    print(row("all", len(ok), total))
    counts = collections.Counter()
    for r in ok:
        counts.update(r["data"]["counts"])
    print("sum over bugs:", dict(sorted(counts.items())))
    print("share of the executed methods that a data walk reaches, median:", middle([r["data"]["strength"] for r in ok if r["data"]["strength"] is not None]))
    print("\nPart 2. Mutants")
    print(f"{'project':16s} bugs  mutants  made fail   methods: all  in stack   hard: found  lost     statement: used  not used  no element   ended by time or memory (lost)")
    rows = collections.Counter()
    for p, xs in sorted(projects.items()):
        c = mutants(xs)
        rows += c
        print(mrow(p, len(xs), c))
    print(mrow("all", len(ok), rows))
    killed = [m for r in ok for m in r["mutants"] if m.get("kind") == "fail"]
    alive = [m for r in ok for m in r["mutants"] if m["verdict"] == "changed nothing" and "reached" in m]
    print("share of the executed methods that the walk reaches, median:", middle([m["share"] for m in killed]), "; of the statements with tried mutants that it uses, median:", middle([m["line_share"] for m in killed]))
    print("verdicts:", dict(collections.Counter(m["verdict"] for r in ok for m in r["mutants"])), "alive from the test line:", len(alive), "reached", sum(m["reached"] for m in alive))
    print("records without mutants:", [r["name"] for r in ok if not r["mutants"]])
    print("\nLost pairs by group")
    lost = collections.defaultdict(dict)
    for r in ok:
        for x in r["data"]["lost"]:
            lost[x["what"], x["inner"], group(x)].setdefault((x["field"], x["reader"].split(":")[0], x["writer"].split(":")[0]), (r["name"], x))
    for k, xs in sorted(lost.items(), key=lambda x: -len(x[1])):
        print(f"\n== {' / '.join(k)}: {len(xs)} distinct")
        for name, x in list(xs.values())[:40]:
            print(f"   {name} {x['field'].rsplit('/', 1)[-1]} | R {x['reader']} `{x['read'][:110]}` | W {x['writer']} `{x['written'][:110]}` | {x['why']}")
    print("\nLost mutants")
    seen = set()
    for r in ok:
        for m in r["mutants"]:
            if m.get("kind") and (m["verdict"] != "found" or m["statement"] is not True):
                key = m["path"], m["method"], m["line"], m["verdict"]
                if key not in seen:
                    seen.add(key)
                    print(f"   {r['name']} {m['verdict']} {'' if m['verdict'] != 'found' else 'statement ' + str(m['statement'])} {m['kind']} hard={m['hard']} {m['method']} {m['path']}:{m['line']} {m['op']} `{m['change'][:100]}` "
                          f"{m['error'].rsplit('.', 1)[-1]} | text `{m.get('text', '')[:100]}` | start {m.get('start', [])[:2]} | callers {m.get('callers', [])[:3]}")


def row(name, n, c):
    cells = "".join(f"{c[k, 'between'] - c[k, 'between', 'lost']:>9d}/{c[k, 'between']:<8d}" for k in KINDS)
    return f"{name:16s} {n:4d} {cells}{sum(c[k, 'between', 'lost'] for k in KINDS):8d} {sum(c[k, 'inside'] for k in KINDS):18d}, {sum(c[k, 'inside', 'lost'] for k in KINDS)}"


def mutants(xs):
    c, methods = collections.Counter(), {}
    for r in xs:
        for m in r["mutants"]:
            c["tried"] += 1
            if m.get("kind") == "excused":
                c["excused"] += 1
                c["excused lost"] += m["verdict"] != "found"
            if m.get("kind") != "fail":
                continue
            c["failed"] += 1
            if m["verdict"] == "found":
                c["statement " + str(m["statement"])] += 1
            key = r["name"], m["path"], m["method"]
            old = methods.get(key, (True, False))
            methods[key] = old[0] and m["verdict"] == "found", old[1] or m["hard"]
    c["methods"] = len(methods)
    c["easy"] = sum(not h for _, h in methods.values())
    c["found"] = sum(f and h for f, h in methods.values())
    c["lost"] = sum(not f for f, h in methods.values())
    return c


def mrow(name, n, c):
    return (f"{name:16s} {n:4d} {c['tried']:8d} {c['failed']:10d} {c['methods']:14d} {c['easy']:9d} {c['found']:13d} {c['lost']:5d} {c['statement True']:19d} {c['statement False']:9d} {c['statement None']:11d} "
            f"{c['excused']:15d} ({c['excused lost']})")


if __name__ == "__main__":
    main()
