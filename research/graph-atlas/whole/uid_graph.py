"""Reconcile both versions of TRAFODION-5 without rewriting the native receipts."""
import csv
import os
from pathlib import Path
import subprocess as sp
import sys
import tempfile

from whole.native_check import read, verify_stream
from whole.native_graph import build, encode, syntax
from whole.native_sources import cases, inventory, sha
from whole.native_uid import CPP, JAVA, ISSUE, PAIR, verify

PATHS = Path("results/uid-paths.csv")
BASE = Path("whole/results/native/coverage.csv")
RELEVANT = set("highOrderBits lastGeneratedUID tempLastGeneratedUID uniqueValue monNodeId "
               "monProcessId lnxOsTid pidBits rtnCode tempValue currentTime lastTime systemColdLoadTime "
               "timeSinceColdLoad monProcessType monZoneId lnxOsPid ts lastGeneratedUID_mutex "
               "pthread_mutex_lock pthread_mutex_unlock nanosleep msg_mon_get_my_info".split())


def save(dest, name, rows):
    dest.mkdir(exist_ok=True, parents=True)
    with (dest / (name + ".csv")).open("w") as f:
        out = csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n")
        out.writeheader()
        out.writerows(rows)


def inputs(mirrors, scratch):
    row, = cases(ISSUE)
    pair, = (r for r in read(PAIR) if r["issue"] == ISSUE)
    old = inventory(mirrors, row)
    repo = (mirrors / "trafodion.git").resolve()
    env = dict(os.environ, GIT_ALTERNATE_OBJECT_DIRECTORIES=str(repo / "objects"),
               GIT_NO_LAZY_FETCH="1", GIT_NO_REPLACE_OBJECTS="1")
    with tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR", scratch)) as tmp:
        verify(mirrors, scratch, Path(tmp))
        assert sp.check_output(["perl", "atlas/uid_paths.pl", tmp], env=env) == PATHS.read_bytes()
    trees = {}
    for version in ("parent", "fix"):
        raw = sp.check_output(["git", "-C", repo, "ls-tree", "-rz", pair[version]])
        tree = {}
        for record in raw.split(b"\0")[:-1]:
            info, path = record.split(b"\t", 1)
            mode, kind, key = info.split()
            tree[path] = (mode, key.decode())
        trees[version] = tree
    assert trees["parent"].keys() == trees["fix"].keys()
    assert {p for p, v in trees["parent"].items() if v != trees["fix"][p]} == {JAVA.encode(), CPP.encode()}
    assert all(trees["parent"][p][1] == old[p][1] for p in old)
    for version, tree in trees.items():
        files = {path: (i, tree[path][1], lang) for path, (i, key, lang) in old.items()}
        digest = sha(encode([(path.hex(), *files[path]) for path in sorted(files)]))
        meta = dict(row)
        if version == "fix":
            # Use a distinct snapshot anchor. No post-fix Java CPG is assumed.
            meta.update(parent=pair[version], file_graph=sha(encode(["uid-fix-v1", pair[version], digest])))
        yield version, meta, files, digest, tree


def owner(nodes, i):
    while i >= 0 and nodes[i][0] != "function":
        i = nodes[i][1]
    return i


def capture(stream, fid, nodes, version, records):
    mapping = {}
    for i, n in enumerate(nodes):
        if n[6] not in RELEVANT or n[0] not in {"call", "init", "read", "write", "update"}:
            continue
        j = owner(nodes, i)
        if j >= 0 and nodes[j][6] in ("generateUniqueValue", "generateUniqueValueFast"):
            mapping[f"{fid}.{i}".encode()] = i, j
    total = 0
    for line in stream:
        if line.startswith(b"E\t"):
            total += 1
            if line.startswith((b"E\treads\t", b"E\twrites\t", b"E\tcalls\t")):
                _, role, a, b, state = line.rstrip(b"\n").split(b"\t")
                occurrence = b if role == b"reads" else a
                if occurrence in mapping:
                    i, j = mapping.pop(occurrence)
                    target = a if role == b"reads" else b
                    local = target.startswith(str(fid).encode() + b".")
                    if local and role != b"calls":
                        decl = int(target.split(b".")[1])
                        assert owner(nodes, decl) == j and nodes[decl][6] == nodes[i][6]
                    records.append(dict(version=version, function=nodes[j][6], line=nodes[i][4],
                                        name=nodes[i][6], kind=nodes[i][0], edge=f"{version}:E{total}",
                                        role=role.decode(), src=a.decode(), dst=b.decode(),
                                        state=state.decode(), occurrence=occurrence.decode()))
        yield line
    assert not mapping


def main(mirrors, scratch, out):
    metrics, edges = [], []
    for version, meta, files, digest, _ in inputs(mirrors, scratch):
        fid, key, lang = files[CPP.encode()]
        assert {r["blob"] for r in read(PATHS) if r["version"] == version} == {key}
        nodes, _ = syntax(scratch, key, lang)
        with tempfile.TemporaryFile(dir=os.environ.get("TMPDIR", scratch)) as stream:
            row = build(meta, files, scratch, stream)
            if version == "parent":
                before, = (r for r in read(BASE) if r["issue"] == ISSUE)
                assert {k: str(v) for k, v in row.items()} == before
            assert row["parsed"] == row["verified"] == len(files) == 3807
            stream.seek(0)
            n, e = verify_stream(row, capture(stream, fid, nodes, version, edges), {})
        metrics.append(dict(version=version, revision=meta["parent"], blob=key, native=len(files),
                            manifest=digest, anchor=meta["file_graph"], graph=row["graph_sha256"],
                            nodes=n, edges=e))
        print(version, n, e, row["graph_sha256"], flush=True)
    save(out, "graphs", metrics)
    save(out, "bindings", edges)


if __name__ == "__main__":
    assert __debug__
    main(*map(Path, sys.argv[1:]))
