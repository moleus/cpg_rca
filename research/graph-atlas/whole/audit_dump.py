"""Recompute the digest, graph closure and receiver BFS solely from the exported edge list."""

import csv
import gzip
import hashlib
import sys
from collections import defaultdict, deque
from pathlib import Path


def audit(path, expected=None):
    nodes = {}
    methods = {}
    files = set()
    calls = []
    back = defaultdict(list)
    edges = set()
    roles = {}
    search = {}
    stats = {}
    fingerprint = hashlib.sha256()
    nedge = 0
    digest = None
    with gzip.open(path, "rb") as lines:
        for line in lines:
            if line[:2] in {b"M\t", b"N\t", b"E\t", b"C\t"}:
                fingerprint.update(line)
            tag, *r = line.decode().rstrip("\n").split("\t")
            if tag == "M":
                assert int(r[0]) == len(methods) + 1
                methods[int(r[0])] = r[1]
            elif tag == "N":
                i = int(r[0])
                assert i == len(nodes) + 1
                nodes[i] = (r[1], int(r[2]), int(r[3]), r[4], r[5], int(r[6]))
            elif tag == "C":
                calls.append(tuple(map(int, r)))
            elif tag == "E":
                a, b = int(r[0]), int(r[1])
                nedge += 1
                assert a in nodes and b in nodes
                edges.add((a, b, r[2]))
                if r[2] not in ("indexedBuffer", "voidReceiver"):
                    back[b].append(a)
            elif tag == "F":
                assert r[0] not in files
                files.add(r[0])
            elif tag == "P" and r[0] == "1":
                search[int(r[1])] = (int(r[2]), r[3])
            elif tag == "R":
                assert methods[int(r[0])] == r[1]
                roles[int(r[0])] = int(r[8])
            elif tag == "S":
                stats[r[0]] = int(r[1])
            elif tag == "D":
                digest = r[0]
    assert fingerprint.hexdigest() == digest
    if expected is not None:
        assert digest == expected
    assert (len(nodes), nedge, len(calls), len(methods)) == (
        stats["nodes"],
        stats["edges"],
        stats["methodEdges"],
        stats["methods"],
    )
    assert methods.keys() == roles.keys()
    assert all(k.rsplit(":", 1)[0] in files for k in methods.values())
    for a, b, i in calls:
        assert a in methods and b in methods and nodes[i][2:4] == (a, "call")
    roots = set()
    for i, (p, _, owner, op, name, decl) in nodes.items():
        assert (
            p in files
            and (not owner or owner in methods)
            and (not decl or decl in nodes)
        )
        role = roles.get(owner, 0)
        if role & 2 and op in ("call", "throw"):
            roots.add(i)
        if (
            role & 1
            and op == "call"
            and name.lower()
            in ("info", "warn", "error", "fatal", "trace", "debug", "log", "warning")
        ):
            roots.add(i)
    dist = {i: 0 for i in roots}
    q = deque(roots)
    while q:
        i = q.popleft()
        if dist[i] == 24:
            continue
        for other in back[i]:
            if other not in dist:
                dist[other] = dist[i] + 1
                q.append(other)
    assert dist.keys() == search.keys() and len(dist) == stats["visited_receiver"]
    for i, (parent, kind) in search.items():
        if not parent:
            assert i in roots
        else:
            assert (i, parent, kind) in edges and dist[i] == dist[parent] + 1
    print(
        "verified",
        len(files),
        "paths",
        len(methods),
        "methods",
        len(nodes),
        "nodes",
        nedge,
        "edges",
        len(calls),
        "call links",
        len(dist),
        "reachable",
        digest,
    )
    return nodes, edges, methods, dist


def example():
    key = "SQOOP-1400"
    with open("results/sqoop-build.csv") as f:
        meta = next(
            r for r in csv.DictReader(f) if r["issue"] == key and r["scope"] == "all"
        )
    nodes, edges, methods, dist = audit("results/SQOOP-1400.all.tsv.gz", meta["digest"])
    route = [15739, 6058, 6059, 6060, 4242, 6056, 6055, 19846, 19843, 17219, 19017]
    rels = [
        "argument",
        "use",
        "assign",
        "store",
        "load",
        "yield",
        "return",
        "operand",
        "yield",
        "return",
    ]
    assert methods[nodes[route[0]][2]].endswith(
        "MySQLManager.java:66-80 initOptionDefaults"
    )
    assert all(
        (u, v, k) in edges for u, v, k in zip(route[:-1], route[1:], rels, strict=True)
    )
    assert [dist[i] for i in route] == list(range(10, -1, -1))
    print("Confirmed 10-edge path from initOptionDefaults to SqlManager.java:269")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        audit(Path(sys.argv[1]))
    else:
        example()
