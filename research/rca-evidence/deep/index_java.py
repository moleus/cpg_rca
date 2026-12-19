"""Parse exact Java blobs once. Store an untrusted code corpus as JSON + compressed bytes."""

import bisect
import json
import os
import re
import sqlite3
import subprocess
import sys
import time
import zlib
from collections import defaultdict
from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait

import tree_sitter as ts
import tree_sitter_java

from inputs import TMP, cases, root, tree

LANG = ts.Language(tree_sitter_java.language())
PARSER = ts.Parser(LANG)
QUERY = ts.Query(
    LANG,
    """
[(method_declaration) (constructor_declaration)] @m
(method_invocation) @call
(object_creation_expression) @new
[(field_declaration) (local_variable_declaration) (formal_parameter) (catch_formal_parameter) (enhanced_for_statement)] @binding
[(class_declaration) (enum_declaration) (interface_declaration) (record_declaration)] @owner
""",
)
LITS = ts.Query(LANG, "(string_literal) @str")


def captures(query, node):
    return ts.QueryCursor(query).captures(node)


def field(n, key):
    return n.child_by_field_name(key) if n else None


def val(n):
    return n.text.decode("utf8", "replace") if n else ""


def name(n):
    return val(field(n, "name"))


def typename(s):
    return s.split("<", 1)[0].split("[")[0].strip().split(".")[-1].split(" ")[-1]


def row(n):
    return n.start_point.row + 1


def args(n):
    a = field(n, "arguments")
    return [c for c in a.named_children if "comment" not in c.type] if a else []


def lit(n):
    return [
        val(x)[1:-1]
        for x in sorted(captures(LITS, n).get("str", []), key=lambda x: x.start_byte)
    ]


def token_chunks(segments):
    chunks = []
    for seg in segments:
        for chunk in re.split(r"\{\d*\}|%[-.#0-9]*[A-Za-z]|\\[nrt]", seg):
            part = re.findall(r"[a-z0-9]+", chunk.lower())
            if part:
                chunks.append(part)
    return chunks


def analyze(data):
    doc = PARSER.parse(data).root_node
    found = captures(QUERY, doc)
    ms = sorted(found.get("m", []), key=lambda n: n.start_byte)
    owners = sorted(found.get("owner", []), key=lambda n: n.start_byte)

    def lookup(nodes):
        starts = [n.start_byte for n in nodes]
        ends = [n.end_byte for n in nodes]

        def index(n):
            pos = bisect.bisect_right(starts, n.start_byte) - 1
            while pos >= 0 and ends[pos] < n.end_byte:
                pos -= 1
            return pos

        return index

    method_id = lookup(ms)
    owner_id = lookup(owners)
    owner_names = [name(o) for o in owners]
    methods = []
    for m in ms:
        k = owner_id(m)
        owner = owner_names[k] if k >= 0 else ""
        params = field(m, "parameters")
        params = (
            [
                n
                for n in params.named_children
                if n.type in ("formal_parameter", "spread_parameter")
            ]
            if params
            else []
        )
        methods.append(
            [
                owner,
                name(m),
                len(params),
                row(m),
                m.end_point.row + 1,
                m.start_byte,
                m.end_byte,
            ]
        )
    bindings = defaultdict(list)
    for n in sorted(found.get("binding", []), key=lambda n: n.start_byte):
        t = typename(val(field(n, "type")))
        if not t:
            continue
        mid = -1 if n.type == "field_declaration" else method_id(n)
        ids = (
            [name(v) for v in n.named_children if v.type == "variable_declarator"]
            if n.type in ("field_declaration", "local_variable_declaration")
            else [name(n)]
        )
        for variable in ids:
            bindings[mid, variable].append((n.start_byte, t))
    calls = []
    sites = []
    for c in sorted(
        found.get("call", []) + found.get("new", []), key=lambda n: n.start_byte
    ):
        mid = method_id(c)
        if mid < 0:
            continue
        obj = val(field(c, "object"))
        constructor = c.type == "object_creation_expression"
        method = typename(val(field(c, "type"))) if constructor else name(c)
        if not method:
            continue
        av = args(c)
        if (
            method.lower()
            in (
                "trace",
                "debug",
                "info",
                "warn",
                "error",
                "fatal",
                "warning",
                "severe",
                "log",
                "println",
                "print",
            )
            and av
        ):
            chunks = token_chunks(lit(av[0])) or token_chunks(
                lit(field(c, "arguments"))
            )
            if chunks:
                sites.append([mid, row(c), c.start_byte, method.lower(), chunks])
        if constructor:
            receiver = method
        elif obj in ("", "this"):
            receiver = methods[mid][0]
        elif obj == "super":
            receiver = ""
        else:
            variable = obj.split(".")[-1]
            receiver = variable if variable[:1].isupper() else ""
            for k in (mid, -1):
                candidates = bindings.get((k, variable))
                if not candidates:
                    continue
                idx = (
                    bisect.bisect_left(candidates, (c.start_byte, "")) - 1
                    if k == mid
                    else len(candidates) - 1
                )
                if idx >= 0:
                    receiver = candidates[idx][1]
                    break
        calls.append([mid, row(c), c.start_byte, receiver, method, len(av)])
    return methods, calls, sites, doc.has_error


def db(repo):
    con = sqlite3.connect(TMP / (repo + ".sqlite"), timeout=60)
    con.execute(
        "CREATE TABLE IF NOT EXISTS blobs (sha TEXT PRIMARY KEY, source BLOB, defs BLOB, calls BLOB, sites BLOB, errors INT)"
    )
    return con


def encode(value):
    return zlib.compress(json.dumps(value, separators=(",", ":")).encode(), 1)


def decode(value):
    return json.loads(zlib.decompress(value))


def work(job):
    key, src = job
    defs, calls, sites, error = analyze(src)
    return (
        key,
        zlib.compress(src, 2),
        encode(defs),
        encode(calls),
        encode(sites),
        int(error),
    )


def batch(repo, keys):
    proc = subprocess.Popen(
        ["git", "-C", str(root(repo) / repo), "cat-file", "--batch"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
    )
    for k in keys:
        proc.stdin.write(k.encode() + b"\n")
        proc.stdin.flush()
        h, typ, size = proc.stdout.readline().split()
        assert h.decode() == k and typ == b"blob"
        data = proc.stdout.read(int(size))
        assert proc.stdout.read(1) == b"\n"
        yield k, data
    proc.stdin.close()
    assert proc.wait() == 0


def build_index(repo, pool):
    start = time.monotonic()
    wanted = set()
    for x in cases(repo):
        wanted.update(tree(x).values())
    with db(repo) as con:
        con.execute("pragma synchronous=NORMAL")
        remaining = sorted(
            wanted - set(r[0] for r in con.execute("select sha from blobs"))
        )
        print(repo, "distinct", len(wanted), "remaining", len(remaining), flush=True)
        # Start worker processes before opening Git pipes so they cannot inherit stdin.
        pool.submit(int, 0).result()
        stream = batch(repo, remaining)
        pending = set()
        received = 0
        complete = False
        while pending or not complete:
            while not complete and len(pending) < 80:
                job = next(stream, None)
                if job is None:
                    complete = True
                else:
                    pending.add(pool.submit(work, job))
            done, pending = wait(pending, return_when=FIRST_COMPLETED)
            for future in done:
                con.execute("insert into blobs values (?,?,?,?,?,?)", future.result())
                received += 1
                if received % 300 == 0:
                    con.commit()
                if received % 1500 == 0 or received == len(remaining):
                    print(
                        repo, received, round(time.monotonic() - start, 1), flush=True
                    )
        assert received == len(remaining)
        con.commit()


if __name__ == "__main__":
    with ProcessPoolExecutor(int(os.environ.get("WORKERS", "3"))) as pool:
        for repo in sys.argv[1:]:
            build_index(repo, pool)
