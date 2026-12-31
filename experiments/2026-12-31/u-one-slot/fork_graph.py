"""Supplementary pre-outcome arm using the original pinned fork's FlowGraph."""
from collections import defaultdict, Counter
import json
from pathlib import Path
import sys
import urllib.request

from predict import parse, rank, GRAPH, encode, digest

REV = "a420a295b51645721ddcfb84da61d83941045bf5"
FILES = {
    "scale/javafacts.py": "d3fea71278265d674834f12d7dcbb105532e9174a21b7e5e695add1ae6ea53ec",
    "scale/snapshot.py": "65ec6cb096e25a0658dfc0e9e116504a8f0cb10f41444a1d514bdf5f2fe9ee71",
    "flow/flowfacts.py": "1641fcb95b9af4399c2bb98ed416d0e9f4b1a72d6277eb12cc20b3370b7834d9",
    "flow/flowgraph.py": "c759fa11be2d56be63b10675ccf52f0e3c0dc6899a265ea05e09e9e6a07bcd84"
}


def load(folder):
    folder.mkdir(exist_ok=True)
    for name, pin in FILES.items():
        dest = folder / Path(name).name
        if not dest.exists():
            url = f"https://raw.githubusercontent.com/moleus/cpg_rca/{REV}/research/{name}"
            with urllib.request.urlopen(url, timeout=90) as r:
                body = r.read()
            if digest(body) != pin:
                raise ValueError(f"Different content at {name}")
            dest.write_bytes(body)
        if digest(dest.read_bytes()) != pin:
            raise ValueError(f"Unexpected dependency at {dest}")
    sys.path.insert(0, str(folder))
    import javafacts, snapshot, flowfacts, flowgraph
    return javafacts, snapshot.Snapshot, flowfacts, flowgraph.FlowGraph


def run(blind, dependencies, output):
    if not __debug__:
        raise ValueError("Assertions required")
    jf, Snapshot, ff, FlowGraph = load(dependencies)
    sys.setrecursionlimit(20000)
    inputs = json.loads((blind / "inputs.json").read_bytes())
    grouped = defaultdict(list)
    for key, row in inputs.items():
        grouped[row["snapshot"]].append(key)
    cache, results, stats = {}, {}, Counter()
    for rev, keys in sorted(grouped.items()):
        root = blind / rev
        methods, files, extra = [], [], []
        for source in sorted(root.rglob("*.java"), key=lambda p: p.relative_to(root).as_posix()):
            path = source.relative_to(root).as_posix()
            code = source.read_bytes()
            k = path, digest(code)
            if k not in cache:
                data = jf.parse_file(code)
                facts = (data.package, data.imports, data.types, data.methods)
                cache[k] = parse(path, code) or [], facts, ff.parse(code, data)
            index, facts, flow = cache[k]
            methods.extend(index)
            files.append((path, facts))
            extra.append(flow)
        snap = Snapshot(files)
        snap.build(False)
        graph = FlowGraph(snap, extra)
        locations = defaultdict(list)
        for i in range(snap.n):
            m = snap.m(i)
            locations[snap.path(i), m[jf.M_START], m[jf.M_END], m[jf.M_NAME]].append(i)
        ids = {}
        for j, m in enumerate(methods):
            loc = (m.path, m.start, m.end, "<init>" if m.constructor else m.name)
            if len(locations[loc]) == 1:
                ids[j] = locations[loc][0]
        stats.update(methods=len(methods), mapped=len(ids))
        spans = [[m.path, m.start, m.end, m.name] for m in methods]
        for key in keys:
            if len(methods) < 50:
                results[key] = None
                continue
            query = inputs[key]["query"]
            # Use exactly the locked seed rule. Evaluate can_call only for these seeds.
            base = rank(query, methods, dict.fromkeys(GRAPH, {}))
            edges = {}
            for seed in base["seeds"]:
                if seed in ids:
                    edges[seed] = {j for j in ids if seed != j and graph.can_call(ids[seed], ids[j])}
            # Reuse the locked common slot selector, assigning the same edges to its inputs.
            arm = rank(query, methods, dict.fromkeys(GRAPH, edges))
            assert all(arm["pools"][a] == arm["pools"]["ast"] for a in GRAPH)
            results[key] = dict(pool=arm["pools"]["ast"], offers=arm["offers"]["ast"],
                                text=base["pools"]["text"], seeds=base["seeds"],
                                index_sha256=digest(encode(spans)), snapshot=rev)
        print(rev[:8], len(ids), len(methods), flush=True)
    body = encode(dict(stats=stats, predictions=results))
    with output.open("xb") as f:
        f.write(body)
    print("supplementary seal", digest(body))


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
