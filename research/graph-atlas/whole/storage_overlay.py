"""Reparse pinned storage annotations, retaining original and alternate binding IDs."""

import io
import re
import sys
from collections import Counter
from pathlib import Path

from whole.native_check import read
from whole.native_graph import global_index, graph_file
from whole.native_sources import read_blob, sha
from whole.native_syntax import analyze
from whole.uid_flow import normalized
from whole.uid_graph import capture, owner, save

BASE = Path("whole/results/uid-flow")
FIELDS = {"lastTime", "highOrderBits"}
DECL = re.compile(
    rb"(?m)^[ \t]*static THREAD_P (?:SQLShareInt64|Int64) (lastTime|highOrderBits) = -1;[ \t]*\r?$"
)


def storage_view(raw):
    changed = normalized(raw)
    matches = list(DECL.finditer(raw))
    if len(matches) != 4 or len(raw) != len(changed):
        raise ValueError("unrecognized storage profile")
    check = bytearray(raw)
    sites = {}
    for match in matches:
        i = raw.index(b"THREAD_P", match.start(), match.end())
        check[i : i + 8] = b" " * 8
        sites[raw.count(b"\n", 0, i) + 1] = match[1].decode()
    if check != changed:
        raise ValueError("unverified replacement")
    nodes = analyze(changed, "cpp")
    annotated_lines = tuple(sites)
    declarations = {}
    for i, n in enumerate(nodes):
        if n[0] in {"missing", "residual", "error"} and any(n[4] <= line <= n[5] for line in annotated_lines):
            raise ValueError("uncertain alternate declaration")
        if n[0] != "local" or n[4] not in sites:
            continue
        j = owner(nodes, i)
        if j < 0 or not n[7] or sites.pop(n[4]) != n[6]:
            raise ValueError("storage context")
        k = nodes[j][6], n[6]
        if k in declarations:
            raise ValueError("duplicate storage")
        declarations[k] = i
    if sites or len(declarations) != 4:
        raise ValueError("missing declaration")
    return nodes, declarations


def coordinate(r):
    return r["function"], r["name"], int(r["line"]), r["kind"]


def repair(version, raw, original):
    nodes, decls = storage_view(raw)
    fid = 6902
    stream = graph_file(fid, nodes, global_index([(fid, nodes)]), Counter())
    edges = []
    for _ in capture(io.BytesIO(stream), fid, nodes, version, edges):
        pass
    remaining = {coordinate(e): e for e in edges if e["name"] in FIELDS}
    if len(remaining) != sum(e["name"] in FIELDS for e in edges):
        raise ValueError("unstable coordinate")
    output = []
    for old in original:
        if old["version"] != version or old["name"] not in FIELDS:
            continue
        fn, name, line, kind = coordinate(old)
        index = decls[fn, name]
        target = f"{fid}.{index}"
        change = nodes[index][4] == line and kind == "read"
        if change and old["state"] != "unknown":
            raise ValueError("conflicting read")
        cur = remaining.pop((fn, name, line, "init" if change else kind))
        bound = cur["src"] if cur["role"] == "reads" else cur["dst"]
        if cur["state"] not in {"lexical", "init"} or bound != target:
            raise ValueError("cross-scope access")
        output.append(
            {
                "version": version,
                "function": fn,
                "name": name,
                "line": line,
                "raw": old["edge"],
                "before": old["state"],
                "old_kind": kind,
                "kind": cur["kind"],
                "state": cur["state"],
                "overlay": cur["edge"].replace(":E", ":local:E"),
                "declaration": target,
                "access": cur["occurrence"],
                "local_graph": sha(stream),
            }
        )
    if remaining:
        raise ValueError("new access")
    return output


def main(scratch, out):
    original = list(read(BASE / "bindings.csv"))
    headers = list(read(BASE / "definitions.csv"))
    result = []
    for g in read(BASE / "graphs.csv"):
        ver = g["version"]
        defs = [r["replacement"] for r in headers if r["version"] == ver]
        if defs != ["__thread", "__thread"]:
            raise ValueError("unverified macro")
        result.extend(repair(ver, read_blob(scratch / "blobs", g["blob"]), original))
    assert len(result) == len({r["raw"] for r in result}) == 46
    assert sum(r["before"] == "unknown" for r in result) == 8
    assert sum(r["old_kind"] != r["kind"] for r in result) == 2
    assert sum(r["kind"] == "init" for r in result) == 8
    save(out, "storage", result)


if __name__ == "__main__":
    assert __debug__
    main(*map(Path, sys.argv[1:]))
