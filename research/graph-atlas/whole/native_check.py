"""Independent receipt arithmetic and streaming graph endpoint checks."""

from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path("whole/results/native")


def read(path):
    with path.open() as f:
        return list(csv.DictReader(f))


def verify(path):
    files = read(Path("results/nineteenth-files.csv"))
    assert len(files) == len({r["issue"] for r in files}) == 70
    records = read(path)
    assert len(records) == len({r["issue"] for r in records})
    expected = {r["issue"]: r for r in files}
    for r in records:
        source = expected[r["issue"]]
        for field in ("file_graph", "repo", "parent", "native"):
            assert r[field] == source[field], (field, r["issue"])
        for field in ("graph_sha256", "coverage_sha256"):
            assert len(bytes.fromhex(r[field])) == 32
        n = {k: int(v) for k, v in r.items() if v.isdigit()}
        assert n["verified"] + n["absent"] == n["native"]
        assert n["unsupported"] == sum(json.loads(r["extensions"]).values())
        assert n["verified"] == n["unsupported"] + n["parsed"]
        assert n["c"] + n["cpp"] == n["parsed"] == n["unit"] + n["error_roots"]
        assert n["error_roots"] <= n["diagnostic_files"] <= n["parsed"]
        assert n["diagnostic_files"] <= n["error"] + n["missing"] + n["residual"]
        for name in ("call", "read", "write", "update"):
            assert n[name] == sum(n[name+"_"+s] for s in ("lexical", "unique", "ambiguous", "unknown"))
        assert n["calls"] == n["call"]
        assert n["reads"] == n["read"] + n["update"]
        assert n["writes"] == n["write"] + n["update"] + n["init"]
    return records


def verify_stream(row, stream, witnesses):
    digest = hashlib.sha256()
    edges, sizes, required = Counter(), Counter(), Counter()
    files, symbols, named = set(), set(), set()
    kinds = Counter()
    first = next(stream)
    assert json.loads(first) == ["file_graph", row["file_graph"]]
    digest.update(first)
    current = None
    for line in stream:
        digest.update(line)
        parts = line.rstrip(b"\n").split(b"\t")
        kind, ident = parts[:2]
        if kind == b"F":
            assert ident not in files
            files.add(ident)
            current = ident
        elif kind == b"S":
            assert ident not in symbols
            symbols.add(ident)
        elif kind == b"N":
            fid, i = ident.split(b".")
            assert fid == current and int(i) == sizes[fid]
            sizes[fid] += 1
            kinds[parts[2]] += 1
            if ident in witnesses:
                expected, lo, hi = witnesses.pop(ident)
                assert parts[2] == expected and (int(parts[5]), int(parts[6])) == (lo, hi)
        else:
            assert kind == b"E"
            edges[ident] += 1
            for ref in parts[2:4]:
                if ref.startswith(b"F"):
                    assert ref[1:] in files
                elif ref[:1].isdigit():
                    fid, idx = ref.split(b".")
                    required[fid] = max(required[fid], int(idx) + 1)
                else:
                    named.add(ref)
    assert not witnesses and named <= symbols
    assert all(sizes[fid] >= n for fid, n in required.items())
    assert len(files) == int(row["parsed"]) and len(symbols) == int(row["symbol"])
    assert sum(sizes.values()) == edges[b"contains"]
    for field in (b"contains", b"candidate", b"reads", b"writes", b"calls"):
        assert edges[field] == int(row[field.decode()])
    for k, v in kinds.items():
        assert v == int(row[k.decode()])
    assert digest.hexdigest() == row["graph_sha256"]
    return len(files) + len(symbols) + sum(sizes.values()), sum(edges.values())


if __name__ == "__main__":
    assert __debug__
    data = verify(ROOT / "coverage.csv")
    if len(sys.argv) == 1:
        assert len(data) == 70 and sum(int(r["native"]) > 0 for r in data) == 42
        print("checked", len(data), sum(int(r["verified"]) for r in data))
    else:
        selected, = (r for r in data if r["issue"] == sys.argv[1])
        targets = {r["node"].encode(): (r["kind"].encode(), int(r["lo"]), int(r["hi"]))
                   for r in read(ROOT / "uid.csv") if r["issue"] == selected["issue"] and r["language"] == "cpp"}
        print(selected["issue"], *verify_stream(selected, sys.stdin.buffer, targets))
