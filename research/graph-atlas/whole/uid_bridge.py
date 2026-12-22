"""Check possible include routes and direct language-boundary evidence on both trees."""
from collections import defaultdict, deque
import os
from pathlib import Path
import re
import subprocess as sp
import sys

from whole.native_graph import syntax
from whole.native_sources import read_blob, oid
from whole.uid_graph import CPP, inputs, owner, save

UID = re.compile(rb"\bgenerateUniqueValue(?:Fast)?\b")
MACRO = re.compile(rb"^\s*#\s*define\s+THREAD_P\s+(\S+)")
HEADER = re.compile(rb'^\s*#\s*include\s+[<"]([^>"]+)[>"]')


def includes(files, raw):
    by_name = defaultdict(list)
    for path in files:
        by_name[path.split(b"/")[-1]].append(path)
    edges = defaultdict(list)
    for path, target in raw:
        for alt in by_name[target.split(b"/")[-1]]:
            if alt == target or alt.endswith(b"/" + target):
                edges[path].append(alt)
    seen = {CPP.encode(): [CPP.encode()]}
    pending = deque(seen)
    while pending:
        path = pending.popleft()
        for other in sorted(edges[path]):
            if other not in seen:
                seen[other] = seen[path] + [other]
                pending.append(other)
    return seen


def scan(mirrors, scratch, out):
    macros, stats = [], []
    for version, meta, files, _, tree in inputs(mirrors, scratch):
        values, headers = [], []
        calls = jni_calls = unknown_owner = jni_names = jni_functions = 0
        for path, (fid, key, lang) in sorted(files.items()):
            raw = read_blob(scratch / "blobs", key)
            for i, line in enumerate(raw.splitlines(), 1):
                m = MACRO.match(line)
                if m:
                    assert m.group(1) == b"__thread"
                    values.append((path, i))
                inc = HEADER.match(line)
                if inc:
                    headers.append((path, inc.group(1)))
            if b"Java_" in raw or UID.search(raw):
                nodes, _ = syntax(scratch, key, lang)
                jni_functions += sum(n[0] == "function" and n[6].startswith("Java_") for n in nodes)
                jni_names += len(re.findall(rb"\bJava_\w*generateUniqueValue(?:Fast)?\b", raw))
                for i, n in enumerate(nodes):
                    if n[0] == "call" and UID.fullmatch(n[6].encode()):
                        calls += 1
                        j = owner(nodes, i)
                        unknown_owner += j < 0
                        jni_calls += j >= 0 and nodes[j][6].startswith("Java_")
        routes = includes(files, headers)
        for path, ln in values:
            fid, key, _ = files[path]
            macros.append(dict(version=version, file=fid, blob=key, line=ln, replacement="__thread",
                               possible_route=" ".join(str(files[p][0]) for p in routes.get(path, []))))
        matches = native_files = 0
        java = [(path, key) for path, (mode, key) in tree.items()
                if mode in (b"100644", b"100755") and path.endswith(b".java")]
        git = ["git", "-C", mirrors / "trafodion.git", "cat-file", "--batch"]
        with sp.Popen(git, stdin=sp.PIPE, stdout=sp.PIPE, env=dict(os.environ, GIT_NO_LAZY_FETCH="1")) as proc:
            for path, key in java:
                if (scratch / "blobs" / key).exists():
                    raw = read_blob(scratch / "blobs", key)
                else:
                    proc.stdin.write(key.encode() + b"\n")
                    proc.stdin.flush()
                    got, kind, size = proc.stdout.readline().split()
                    assert got.decode() == key and kind == b"blob"
                    raw = proc.stdout.read(int(size))
                    assert proc.stdout.read(1) == b"\n" and oid(raw) == key
                matches += len(UID.findall(raw))
                native_files += bool(re.search(rb"\bnative\s+[\w$.<>\[\]]+\s+\w+\s*\(", raw))
            proc.stdin.close()
            assert proc.wait() == 0
        assert len(java) == int(meta["java"])
        stats.append(dict(version=version, native_files=len(files), macro_definitions=len(values),
                          uid_calls=calls, owner_missing=unknown_owner, jni_functions=jni_functions,
                          direct_jni_callers=jni_calls, jni_uid_names=jni_names, java_files=len(java),
                          java_native_pattern=native_files, java_uid_mentions=matches))
        print(stats[-1], flush=True)
    save(out, "definitions", macros)
    save(out, "bridge", stats)


if __name__ == "__main__":
    assert __debug__
    scan(*map(Path, sys.argv[1:]))
