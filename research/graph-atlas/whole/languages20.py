"""Attach verified syntax records to the full file IDs for intake 20."""

import csv
import gzip
import hashlib
import json
import subprocess
import sys
import tempfile
from collections import Counter
from importlib.metadata import version
from pathlib import Path

from whole.language_inventory import TARGET, extension
from whole.language_syntax import GRAMMARS, check, generate, parser
from whole.native_check import verify_stream
from whole.native_graph import build
from whole.native_sources import acquire, language, read_blob, sha


def typed_lines(stream, counts):
    """Hex never uses '-'. Preserve an empty node type as a distinct token."""
    for line in stream:
        if line.startswith(b"N ") and b"  " in line:
            fields = line.rstrip(b"\n").split(b" ")
            assert len(fields) == 9 and fields[6] == b"" and fields[7] and fields[8]
            fields[6] = b"-"
            line = b" ".join(fields) + b"\n"
            counts["empty_types"] += 1
        yield line


def analyze(raw, lang, scratch):
    root = parser(lang).parse(raw).root_node
    counts = Counter()
    with tempfile.TemporaryFile(dir=scratch) as stream:
        generate(root, raw, stream)
        stream.seek(0)
        data = check(typed_lines(stream, counts), root, raw)
    return dict(empty_types=counts["empty_types"], **data)


def entries(row, mirrors):
    raw = subprocess.check_output(["perl", "atlas/file_graph.pl", "--twentieth", mirrors, row["issue"]])
    assert sha(raw) == row["file_graph"]
    seen = set()
    counts = Counter()
    files = {}
    for line in raw.splitlines():
        bits = line.split(b"\t")
        if bits[0] != b"node" or bits[2].decode() not in TARGET | {"java", "other"}:
            continue
        category = bits[2].decode()
        fid, key, path = int(bits[1]), bits[3].decode(), bytes.fromhex(bits[4].decode())
        assert fid not in seen and path not in files
        seen.add(fid)
        counts[category] += 1
        if category in TARGET:
            files[path] = fid, key, category
    for category in TARGET | {"java", "other"}:
        assert counts[category] == int(row[category])
    return files


def snapshot(row, files, scratch, memo):
    parts = {p: (f, k, language(p)) for p, (f, k, kind) in files.items() if kind == "native"}
    with tempfile.TemporaryFile(dir=scratch) as stream:
        with gzip.GzipFile(fileobj=stream, mode="wb", compresslevel=1, mtime=0) as compressed:
            native = build(row, parts, scratch, compressed)
        assert not native["absent"]
        stream.seek(0)
        with gzip.GzipFile(fileobj=stream, mode="rb") as graph:
            native["checked_nodes"], native["checked_edges"] = verify_stream(native, graph, {})
    counts = Counter()
    records = []
    grammars = GRAMMARS | {".jsx": "javascript"}
    for path, (fid, key, category) in sorted(files.items()):
        if category == "native" and language(path) != "unsupported":
            continue
        ext = extension(path)
        counts[category] += 1
        raw = read_blob(scratch / "blobs", key)
        for lang in grammars[ext].split():
            if (key, lang) not in memo:
                memo[key, lang] = analyze(raw, lang, scratch)
            records.append(dict(issue=row["issue"], file=fid, path_sha=sha(path), blob=key, size=len(raw),
                                category=category, ext=ext, grammar=lang, **memo[key, lang]))
    assert counts["native"] == native["unsupported"]
    for category in ("scripts", "jvm"):
        assert counts[category] == int(row[category])
    assert len({r["file"] for r in records}) + native["parsed"] == len(files)
    native["additional_paths"] = sum(counts.values())
    native["additional_parses"] = len(records)
    native["additional_diagnostics"] = sum(r["diagnostics"] for r in records)
    digest = hashlib.sha256()
    for record in records:
        digest.update((json.dumps(record, sort_keys=True) + "\n").encode())
    native["additional_sha256"] = digest.hexdigest()
    return native, records


def save(path, records):
    temp = path.with_suffix(path.suffix + ".writing")
    with temp.open("w") as stream:
        writer = csv.DictWriter(stream, fieldnames=records[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)
    if path.exists():
        assert path.read_bytes() == temp.read_bytes()
    temp.replace(path)


def run(mirrors, scratch, output, keys):
    assert __debug__ and version("tree-sitter-c") == "0.24.2"
    assert version("tree-sitter-cpp") == "0.23.4" and version("tree-sitter") == "0.27.0"
    with open("whole/results/twentieth/file-graph.csv") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == len({row["issue"] for row in rows}) == 39
    assert {row["issue"] for row in rows} >= set(keys) and len(keys) == len(set(keys))
    output.mkdir(exist_ok=True, parents=True)
    scratch.mkdir(exist_ok=True, parents=True)
    memo = {}
    for row in rows:
        key = row["issue"]
        if keys and key not in keys:
            continue
        files = entries(row, mirrors)
        acquire(row, files, scratch)
        native, records = snapshot(row, files, scratch, memo)
        if records:
            save(output / (key + ".files.csv"), records)
        save(output / (key + ".csv"), [native])
        print(key, native["parsed"], native["additional_paths"], native["additional_diagnostics"], flush=True)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:4]), sys.argv[4:])
