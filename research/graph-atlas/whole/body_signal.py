"""Measure observation overlap with source lines, without access to edits."""

import hashlib
import json
import math
import re
import subprocess
from collections import Counter, defaultdict
from itertools import pairwise
from pathlib import Path

import numpy as np

PARSER = Path(__file__).resolve().parents[1] / "atlas" / "query_lines.pl"
FRAME = re.compile(r"\.([\w$<>]+)\(([\w$]+)\.java:(\d+)\)$")
WORD = re.compile(r"[A-Z]+(?=[A-Z][a-z]|\d|[^a-zA-Z]|$)|[A-Z]?[a-z]+|[0-9]+")
IGNORE = frozenset(
    [
        "the",
        "and",
        "for",
        "this",
        "not",
        "with",
        "org",
        "apache",
        "java",
        "lang",
        "com",
        "net",
        "get",
        "set",
        "has",
        "are",
        "new",
        "false",
        "true",
        "void",
        "public",
        "private",
        "static",
        "final",
        "return",
        "null",
        "log",
        "error",
        "info",
        "warn",
        "exception",
        "caused",
        "from",
        "into",
        "class",
        "default",
        "that",
        "can",
        "you",
        "impl",
        "test",
    ]
)
CHANGE = re.compile(
    r"\b(?:put|add|set|write|insert|replace|remove|delete|connect|disconnect|clear|"
    r"update|register|store|append|offer|push)(?:[A-Z][\w$]*)?\s*\("
    r"|(?<![\w$])(?:this\.)?[\w$]+(?:\s*\[[^\]\n]*\])?\s*=(?!=)"
)
CHANNELS = ("logs", "headers", "frames", "point")


def observe(texts):
    source = b"".join(json.dumps(s).encode() + b"\n" for s in texts)
    records = subprocess.check_output(["perl", PARSER], input=source).splitlines()
    assert len(records) == len(texts)
    return [json.loads(row) for row in records]


def symbols(line):
    parts = [w.lower() for w in WORD.findall(line) if len(w) >= 3]
    words = [w for w in parts if w not in IGNORE and not w.isdigit()]
    return set(words).union(a + " " + b for a, b in pairwise(words))


def locate(files, rows, frames):
    uses = defaultdict(set)
    for frame in frames:
        match = FRAME.search(frame)
        if match:
            name, stem, line = match.groups()
            uses[stem, stem if name == "<init>" else name].add(int(line))
    links = defaultdict(list)
    spans = []
    for row in rows:
        path, tail = row[2].rsplit(":", 1)
        extent, name = tail.split(" ", 1)
        start, end = map(int, extent.split("-"))
        if row[1].startswith("u"):
            spans.append(None)
            continue
        assert path in files
        stem = path.rsplit("/", 1)[-1][:-5]
        for line in uses.get((stem, name), ()):
            if start <= line <= end:
                links[stem, name, line].append(path)
        spans.append((path, start, end))
    points = set()
    for (_, _, line), paths in links.items():
        if len(paths) == 1 and 1 <= line <= len(files[paths[0]]):
            points.add((paths[0], line))
    return points, spans


def projection(files, rows, observation):
    lines = {
        name: re.split(r"\r\n?|\n", body.decode("utf-8", errors="replace"))
        for name, body in files.items()
    }
    points, spans = locate(lines, rows, observation[2])
    texts = [*observation, [lines[path][line - 1] for path, line in sorted(points)]]
    queries = [set().union(*(symbols(s) for s in group)) for group in texts]
    query = set().union(*queries)
    count = Counter()
    docs = []
    invalid = 0
    for span in spans:
        shared, writes = set(), set()
        length = 0
        if span:
            path, start, end = span
            if 1 <= start <= end <= len(lines[path]):
                for line in lines[path][start - 1 : end]:
                    tokens = symbols(line)
                    length += len(tokens)
                    found = tokens & query
                    shared.update(found)
                    if found and CHANGE.search(line):
                        writes.update(found)
            else:
                invalid += 1
        count.update(shared)
        docs.append((shared, writes, length))
    seen = sum(1 for _, _, length in docs if length)
    mean = sum(n for _, _, n in docs) / max(1, seen)
    weights = {w: math.log((seen + 1) / (n + 0.5)) for w, n in count.items()}
    fields = (*CHANNELS, "mutation")
    values = np.zeros((len(rows), len(fields)), dtype=np.float64)
    for i, (shared, writes, length) in enumerate(docs):
        if shared:
            penalty = math.sqrt(1 + length / max(1, mean))
            for j, terms in enumerate(queries):
                values[i, j] = math.fsum(weights[w] for w in shared & terms) / penalty
            values[i, -1] = math.fsum(weights[w] for w in writes) / penalty
    stats = {
        "files": len(lines),
        "rows": len(rows),
        "without_declaration": spans.count(None),
        "bad_span": invalid,
        "empty_terms": len(rows) - seen,
        "point_lines": len(points),
        **{k: len(v) for k, v in zip(CHANNELS, queries, strict=True)},
    }
    return fields, values, stats


def row_hash(rows):
    digest = hashlib.sha256()
    for r in rows:
        digest.update(("\t".join(r[:3]) + "\n").encode())
    return digest.hexdigest()
