"""Independent, post-score syntax audit of the full Java and native file inventory."""
import argparse
import csv
import io
import os
import subprocess as sp
from collections import Counter, defaultdict
from importlib.metadata import version
from pathlib import Path

import tree_sitter as ts
import tree_sitter_java

from whole import native_graph as graph
from whole.native_sources import acquire, language, oid, sha

LANG = ts.Language(tree_sitter_java.language())
PARSER = ts.Parser(LANG)
QUERY = ts.Query(LANG, "(method_declaration) @method")
TYPES = {"class_declaration", "record_declaration", "enum_declaration", "interface_declaration"}


def inventory(reader, mirrors, row):
    cmd = ["perl", "-Iatlas", reader / "file_graph.pl", "--inventory", mirrors, row["issue"]]
    raw = sp.check_output(cmd)
    assert sha(raw) == row["inventory"]
    files = {"java": {}, "native": {}}
    ids = set()
    for line in raw.splitlines():
        bits = line.split(b"\t")
        if bits[0] != b"node":
            continue
        _, fid, kind, key, encoded = bits
        assert fid not in ids
        ids.add(fid)
        group = files.get(kind.decode())
        if group is not None:
            path = bytes.fromhex(encoded.decode())
            assert path not in group
            group[path] = (int(fid), key.decode(), language(path))
    assert len(ids) == int(row["nodes"])
    for kind, group in files.items():
        assert len(group) == int(row[kind])
    return files["java"], files["native"]


def escape(part):
    out = []
    data = part.encode("utf-16-be")
    for pos in range(0, len(data), 2):
        unit = int.from_bytes(data[pos:pos + 2], "big")
        c = chr(unit)
        out.append(c if c.isascii() and c.isalnum() else "_" + {"_": "1", ";": "2", "[": "3"}.get(c, f"0{unit:04x}"))
    return "".join(out)


def declarations(raw):
    root = PARSER.parse(raw).root_node
    package = next((p for p in root.named_children if p.type == "package_declaration"), None)
    parts = []
    if package:
        parts = [n.text.decode() for n in tokens(package) if n.type == "identifier"]
    methods = []
    for m in ts.QueryCursor(QUERY).captures(root).get("method", []):
        if not any(t.type == "native" for mod in m.children if mod.type == "modifiers" for t in mod.children):
            continue
        owners = []
        p = m.parent
        supported = not m.has_error
        while p:
            if p.type in TYPES:
                name = p.child_by_field_name("name")
                if not name or not name.text:
                    supported = False
                else:
                    owners.append(name.text.decode())
            if p.type in {"object_creation_expression", "method_declaration", "constructor_declaration",
                          "enum_constant", "block", "ERROR"}:
                supported = False
            p = p.parent
        name = m.child_by_field_name("name")
        key = ""
        if owners and name and supported:
            segments = parts + ["$".join(reversed(owners)), name.text.decode()]
            if all(s and "\\" not in s for s in segments):
                key = "Java_" + "_".join(map(escape, segments))
        methods.append((m.start_byte, m.end_byte, key))
    return root.has_error, sorted(methods)


def tokens(node):
    stack = [node]
    while stack:
        n = stack.pop()
        if n.type in {"package_declaration", "scoped_identifier"}:
            stack.extend(reversed(n.named_children))
        elif n.type == "identifier":
            yield n


def java_sources(mirror, files):
    with sp.Popen(["git", "-C", mirror, "cat-file", "--batch"], stdin=sp.PIPE, stdout=sp.PIPE) as p:
        for path, (fid, key, _) in sorted(files.items()):
            p.stdin.write(key.encode() + b"\n")
            p.stdin.flush()
            actual, kind, size = p.stdout.readline().split()
            assert actual.decode() == key and kind == b"blob"
            blob = p.stdout.read(int(size))
            assert oid(blob) == key and p.stdout.read(1) == b"\n"
            yield fid, blob
        p.stdin.close()
        assert p.wait() == 0


def candidates(names, exports):
    counts = Counter(k for _, _, _, k in names if k)
    for fid, start, end, key in names:
        exact = exports.get(key, []) if key else []
        long_forms = [site for k, entries in exports.items() if key and k.startswith(key + "__") for site in entries]
        state = ("unsupported" if not key else "missing" if not exact and not long_forms
                 else "one_short" if len(exact) == counts[key] == 1 and not long_forms else "ambiguous")
        yield (fid, start, end, sha(key.encode()) if key else "", state, sorted(exact), sorted(long_forms))


def render(rows):
    sink = io.StringIO()
    writer = csv.DictWriter(sink, fieldnames=rows[0], lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return sink.getvalue().encode()


def audit(args):
    with open("results/twentysecond-inventory.csv") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == len({r["issue"] for r in rows}) == 10
    assert sum(int(r["native"]) for r in rows) == 844
    assert sum(int(r["java"]) for r in rows) == 2725
    totals, links = [], []
    for r in rows:
        issue = r["issue"]
        java, native = inventory(args.reader, args.mirrors, r)
        if args.mode == "fetch":
            acquire(r, native, args.scratch)
            continue
        counts = graph.build(dict(r, file_graph=r["inventory"]), native, args.scratch)
        assert not counts["absent"]
        exports = defaultdict(list)
        registration = 0
        for fid, key, lang in sorted(native.values()):
            if lang == "unsupported":
                continue
            nodes, _ = graph.syntax(args.scratch, key, lang)
            for i, n in enumerate(nodes):
                if n[0] == "function" and n[6].startswith("Java_"):
                    exports[n[6]].append([fid, i, n[2], n[3]])
                registration += int(n[0] == "call" and n[6] == "RegisterNatives")
        names = []
        errors = 0
        for fid, raw in java_sources(args.mirrors / (r["repo"] + ".git"), java):
            error, found = declarations(raw)
            errors += int(error)
            names.extend((fid, *m) for m in found)
        statuses = Counter()
        for fid, start, end, digest, state, short, long in candidates(names, exports):
            statuses[state] += 1
            links.append([issue, fid, start, end, digest, state, short, long])
        assert sum(statuses.values()) == len(names)
        totals.append(dict(**counts, java=len(java), java_error_files=errors, native_declarations=len(names),
                           export_functions=sum(map(len, exports.values())), registration_calls=registration,
                           **{"jni_" + k: statuses[k] for k in ("one_short", "ambiguous", "missing", "unsupported")}))
    if args.mode != "fetch":
        for name, data in [("syntax.csv", render(totals)),
                           ("links.jsonl", b"".join(graph.encode(r) + b"\n" for r in links))]:
            target = args.out / name
            if args.mode == "verify":
                assert target.read_bytes() == data, name
            else:
                args.out.mkdir(exist_ok=True, parents=True)
                with target.open("xb") as f:
                    f.write(data)
            print(name, len(data), sha(data))


def main():
    assert __debug__ and os.environ["GIT_NO_LAZY_FETCH"] == os.environ["GIT_NO_REPLACE_OBJECTS"] == "1"
    for package, expected in (("tree-sitter", "0.27.0"), ("tree-sitter-c", "0.24.2"),
                              ("tree-sitter-cpp", "0.23.4"), ("tree-sitter-java", "0.23.5")):
        print(package, version(package))
        assert version(package) == expected
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=("fetch", "build", "verify"))
    for name in ("mirrors", "reader", "scratch", "out"):
        ap.add_argument(name, type=Path)
    args = ap.parse_args()
    args.scratch.mkdir(parents=True, exist_ok=True)
    audit(args)


if __name__ == "__main__":
    main()
