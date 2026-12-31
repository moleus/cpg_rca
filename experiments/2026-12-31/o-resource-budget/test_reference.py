"""Small independent Python checks for graph.cpp."""
import heapq
import struct
import subprocess
import tempfile
from pathlib import Path

from run import BUILD, HERE, Q, check, worker


def reference(rows, features, source, signature, beam):
    def rank(v):
        return (features[v] ^ signature).bit_count(), v

    seen, visited, scans, layer = {source}, [], 0, [source]
    for _ in range(8):
        new = []
        for u in layer:
            for v in rows[u]:
                scans += 1
                if v not in seen:
                    new.append(v)
                    visited.append(v)
                    seen.add(v)
                if scans == 4096 or len(visited) == 1024:
                    return scans, sorted(visited, key=rank)[:10], visited
        layer = sorted(new, key=rank)[:8] if beam else new
    return scans, sorted(visited, key=rank)[:10], visited


def audit(folder, rows, features, queries, indices):
    oracle = worker(folder, "oracle")
    for i in indices:
        signature, source = queries[i]
        exact = heapq.nsmallest(10, (v for v in range(len(features)) if v != source),
                                key=lambda v: ((features[v] ^ signature).bit_count(), v))
        check(list(map(int, oracle[i].split(",")[2].split())) == exact)
    for layout in ("adj", "csr"):
        for policy in ("bfs", "beam"):
            result = worker(folder, "bench", "calls", layout, policy)
            for i in indices:
                signature, source = queries[i]
                expect = reference(rows, features, source, signature, policy == "beam")
                row = result[i+1].split(",")
                actual = int(row[1]), list(map(int, row[-2].split())), list(map(int, row[-1].split()))
                check(actual == expect, f"mismatch on {layout}, {policy}, {i}")


def fixtures(folder):
    rows = [[] for _ in range(1200)]
    rows[0] = [0]*4096 + [1]
    rows[1] = list(range(2, 1100))
    for u in range(2, 12):
        rows[u] = [u, u+1, u+1]
    rows[20] = list(range(39, 29, -1))
    for u in rows[20]:
        rows[u] = [u+10]
    # q4 is isolated. The final fixture forces a tie on every distance.
    rows[100] = [101, 100, 103, 105, 101, 104]
    features = [0]*len(rows)
    queries = [(0, x) for x in [0, 1, 2, 20, 90, 100]] * (Q//6+1)
    (folder / "calls").write_bytes(b"".join(struct.pack("=II", u, v)
        for u, row in enumerate(rows) for v in row))
    (folder / "features").write_bytes(bytes(len(features)*8))
    (folder / "queries").write_bytes(b"".join(struct.pack("=QII", s, u, 0)
        for s, u in queries[:Q]))
    audit(folder, rows, features, queries, range(6))
    print("PASS edge and node caps, loops, duplicates, depth, width, ties and empty row")


def generated(folder):
    worker(folder, "prepare", 100000, "islands", 17)
    rows = [[] for _ in range(100000)]
    for u, v in struct.iter_unpack("=II", (folder / "calls").read_bytes()):
        rows[u].append(v)
    features = [x for x, in struct.iter_unpack("=Q", (folder / "features").read_bytes())]
    queries = [(s, u) for s, u, _ in struct.iter_unpack("=QII", (folder / "queries").read_bytes())]
    audit(folder, rows, features, queries, [0, 1, 2, 3, 4, 79, 159])
    print("PASS independent Python traversal and brute-force kNN on seven island queries")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(dir=Path.cwd()) as temp:
        path = Path(temp)
        subprocess.run(BUILD + ["graph.cpp", "-o", str(path / "graph")], cwd=HERE, check=True)
        fixtures(path)
        generated(path)
