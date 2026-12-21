"""Parse every Java file in the six intakes. Reuse identical path/blob syntax per project."""

import hashlib
import json
import os
import subprocess
import sys
import time
from collections import defaultdict
from pathlib import Path

from . import alternative_run as ar
from .alternative_primary import tables


def decode(raw, index):
    n = shift = 0
    while True:
        b = raw[index]
        index += 1
        n |= (b & 127) << shift
        if b < 128:
            return n, index
        shift += 7
        assert shift <= 28


def split(raw):
    # A token uses base-128 little-endian groups. Start delta zigzag+1, then
    # (selector minus start) zigzag times two plus the constructor bit.
    begin = i = count = 0
    while i < len(raw):
        a, i = decode(raw, i)
        if a:
            _, i = decode(raw, i)
            count += 1
        else:
            n, i = decode(raw, i)
            assert n == count
            yield count, raw[begin:i]
            begin = i
            count = 0
    assert begin == len(raw)


def compile_parser():
    dest = ar.out / "syntax-classes"
    dest.mkdir(exist_ok=True)
    src = (ar.classes / "Whole.java").read_text()
    a = src.index("            task.analyze();")
    b = src.index('            g.totals.put("syntax"', a)
    src = src[:a] + src[b:]
    (dest / "Whole.java").write_text(src)
    subprocess.run(
        [
            "java",
            "-m",
            "jdk.compiler/com.sun.tools.javac.Main",
            "-proc:none",
            "-cp",
            ar.classes,
            "-d",
            dest,
            dest / "Whole.java",
        ],
        check=True,
    )


def manifest(git, row, filehash):
    tree = (
        subprocess.check_output([*git, "rev-parse", row["parent"] + "^{tree}"])
        .decode()
        .strip()
    )
    assert tree == row["tree"]
    paths = {}
    for item in subprocess.check_output(
        [*git, "ls-tree", "-rz", "--full-tree", tree]
    ).split(b"\0"):
        if not item.endswith(b".java"):
            continue
        header, name = item.split(b"\t", 1)
        mode, kind, oid = header.split()
        assert kind == b"blob" and mode in (b"100644", b"100755")
        path = name.decode()
        assert path not in paths
        paths[path] = oid.decode()
    assert filehash(paths) == row["java_manifest_sha256"] and len(paths) == int(
        row["regular_java"]
    )
    return sorted(paths.items())


def source(proc, oid):
    proc.stdin.write(oid.encode() + b"\n")
    proc.stdin.flush()
    h, kind, length = proc.stdout.readline().split()
    raw = proc.stdout.read(int(length))
    assert proc.stdout.read(1) == b"\n" and h.decode() == oid and kind == b"blob"
    assert (
        len(raw) == int(length)
        and hashlib.sha1(b"blob " + length + b"\0" + raw).hexdigest() == oid
    )
    return raw


class Syntax(ar.Capture):
    def __init__(self, records):
        super().__init__(records)
        self.methods = {}

    def __call__(self, line):
        if line.startswith(b"F\t"):
            _, path, n, *_ = line.decode().split("\t")
            self.methods[path] = int(n)
        super().__call__(line)


def read_files(proc, batch, cache, worker, records):
    files = {path: source(proc, oid) for path, oid in batch}
    capture = Syntax(records)
    seeds = ar.seeds_for({"lines": []}, records, False)
    stats = worker.run(files, seeds, lambda _: False, capture)
    capture.finish(stats, files)
    assert stats["nodes"] == 0 and stats["methods"] == sum(capture.methods.values())
    units = iter(split(capture.coord))
    byfile = defaultdict(list)
    calls = defaultdict(list)
    for i, (name, _) in capture.owners.items():
        byfile[name.rsplit(":", 1)[0]].append((int(i), name))
    for c in capture.calls:
        calls[c[1]].append(c)
    methods = positions = 0
    for key in batch:
        path = key[0]
        if path.split("/")[-1] == "module-info.java":
            cache[key] = (0, 0, b"", [], [])
            continue
        count, coords = next(units)
        assert count == capture.file_counts[path]
        names = []
        relevant = []
        for idx, name in byfile[path]:
            assert methods < idx <= methods + capture.methods[path]
            names.append((idx - methods, name))
            for ordinal, m, callee, a, b, node in calls[idx]:
                assert positions < ordinal <= positions + count and not node
                relevant.append([ordinal - positions, m - methods, callee, a, b, 0])
        cache[key] = (capture.methods[path], count, coords, names, relevant)
        positions += count
        methods += capture.methods[path]
    assert (
        next(units, None) is None
        and positions == capture.n
        and methods == stats["methods"]
    )


def run(wave):
    from . import ninth_graph as graph

    assert wave == graph.wave
    path = ar.out / "syntax" / wave
    path.mkdir(exist_ok=True, parents=True)
    parser = ar.out / "syntax-classes"
    tag = ar.sha((parser / "Whole.class").read_bytes() + ar.fingerprint().encode())
    os.environ["WHOLE_CLASSES"] = os.pathsep.join(map(str, [parser, ar.classes]))
    worker = graph.Worker(heap=384, cpus=1)
    assert not os.getenv("JAVA_TOOL_OPTIONS")
    patched = False
    pairs = ar.pairs(False)
    group = defaultdict(list)
    census = graph.by_key(wave + "-census")
    for r in tables(wave):
        group[r["repo"]].append(r)
    try:
        for repo, rows in sorted(group.items()):
            identity = tag
            fix = wave == "fourteenth" and repo == "drill"
            if fix != patched:
                worker.close()
                worker = graph.Worker(heap=384, cpus=1)
                os.environ.pop("JAVA_TOOL_OPTIONS", None)
                patched = fix
            if fix:
                directory = Path(os.environ["ALT_PARSER"])
                [patch] = directory.rglob("*.class")
                digest = ar.sha(patch.read_bytes())
                matching = {
                    r["issue"] for r in tables(wave, "stock") if r["parser"] == digest
                }
                assert matching == {r["issue"] for r in rows}
                os.environ["JAVA_TOOL_OPTIONS"] = "--patch-module=jdk.compiler=" + str(
                    directory.resolve()
                )
                identity += digest
            git = ["git", "-C", graph.cache / (repo + ".git")]
            records = [r for row in rows for r in pairs[row["issue"]]]
            cache = {}
            with subprocess.Popen(
                [*git, "cat-file", "--batch"],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
            ) as p:
                for r in rows:
                    k = r["issue"]
                    start = time.monotonic()
                    row = census[k]
                    stamp = ar.sha(
                        json.dumps([row, pairs[k], identity], sort_keys=True).encode()
                    )
                    if ar.get(path, k, stamp) is not None:
                        continue
                    entries = manifest(git, row, graph.filehash)
                    need = [z for z in entries if z not in cache]
                    for i in range(0, len(need), 120):
                        read_files(p, need[i : i + 120], cache, worker, records)
                    wanted = {(s, m, c) for s, m, _, c, _ in pairs[k]}
                    owners = {}
                    calls = []
                    cap = Syntax(pairs[k])
                    payload = bytearray()
                    methods = positions = 0
                    for z in entries:
                        n, l, coords, names, sites = cache[z]
                        payload.extend(coords)
                        for i, name in names:
                            if ar.key(name) in cap.wanted:
                                owners[str(methods + i)] = [name, 0]
                        for ordinal, m, c, a, b, _ in sites:
                            owner = methods + m
                            if (
                                str(owner) in owners
                                and (*ar.key(owners[str(owner)][0]), c) in wanted
                            ):
                                calls.append([ordinal + positions, owner, c, a, b, 0])
                        methods += n
                        positions += l
                    assert (methods, positions, len(entries)) == tuple(
                        int(r[c])
                        for c in ("declarations", "sourceInvocations", "parsed")
                    ), (k, methods, positions)
                    cap.coord = bytes(payload)
                    rec = {
                        "issue": k,
                        "manifest": row["java_manifest_sha256"],
                        "stamp": stamp,
                        "owners": owners,
                        "calls": sorted(calls),
                        "coord_sha": ar.sha(cap.coord),
                        "stats": {
                            "methods": methods,
                            "sourceInvocations": positions,
                            "parsed": len(entries),
                        },
                    }
                    ar.put(path, k, rec, cap)
                    assert ar.get(path, k, stamp) == rec
                    print(
                        wave,
                        k,
                        len(entries),
                        len(need),
                        positions,
                        len(calls),
                        round(time.monotonic() - start, 2),
                        flush=True,
                    )
                p.stdin.close()
                assert p.wait() == 0
    finally:
        worker.close()
        os.environ.pop("JAVA_TOOL_OPTIONS", None)


if __name__ == "__main__":
    if sys.argv[1] == "build":
        compile_parser()
    else:
        run(os.environ["ATLAS_INTAKE"])
