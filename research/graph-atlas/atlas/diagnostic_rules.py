"""Signal screening and pre-fix compiler adapter. No issue identifiers or targets."""

import os
import re
import struct
import subprocess
from pathlib import Path

import numpy as np
from whole.choice import worst
from .sixteenth_predict import expanded

FRAME = re.compile(r"([\w.$]+\.[\w$<>]+\([\w$]+\.java:(\d+)\))$")
NULL = re.compile(r"\bNullPointerException\b")
CONFLICT = re.compile(
    r"\b(?:not (?:a|an|of type)|does not implement|cannot be (?:cast|converted)|"
    r"expected (?:an? |type )?|incompatible (?:with|type))\b", re.I
)
QUALIFIED = re.compile(r"\b(?:[a-z][\w$]*\.){2,}[A-Z][\w$]*\b")
DATABASE = re.compile(r"\b(?:[a-z]*sql[a-z]*exception|sqlstate|(?:database|sql) error)\b", re.I)
CLAUSE = re.compile(
    r"\b(?:GROUP\s+BY|ORDER\s+BY|HAVING|WHERE|SELECT|FROM|LIMIT|OFFSET|JOIN|"
    r"UNION|RETURNING|PARTITION\s+BY)\b", re.I
)
DETAIL = ("kind", "tier", "id", "related", "line", "source_line", "detail", "flag", "production")
STATS = ("paths", "methods", "visited", "syntax", "attribution", "order")
RULES = ("field", "dispatch", "clause")
ARMS = {
    "base": (), "field": ("field",), "dispatch": ("dispatch",), "clause": ("clause",),
    "no_field": ("dispatch", "clause"), "no_dispatch": ("field", "clause"),
    "no_clause": ("field", "dispatch"), "union": RULES,
    "flat_dispatch": ("dispatch",), "flat_union": RULES,
    "dispatch_with_tests": ("including_tests",), "flat_with_tests": ("including_tests",),
}


def screen(record):
    expanded(record)  # checks the exact four-channel boundary
    lines = record["logs"] + record["headers"] + record["extra"]
    frames, clauses, messages = set(), set(), set()
    if any(NULL.search(s) for s in lines):
        for frame in record["frames"]:
            if m := FRAME.search(frame):
                frames.update(m.groups())
    for s in lines:
        if CONFLICT.search(s) and QUALIFIED.search(s):
            messages.add(s)
        if DATABASE.search(s):
            # Require a diagnostic referring to a clause, not a query dump.
            for m in CLAUSE.finditer(s):
                if re.search(r"\b(?:in|near|within|at|before|after|inside)\s+[\"'`]?$", s[:m.start()], re.I) or re.match(
                    r"[\"'`]?\s+clause\b", s[m.end():], re.I
                ):
                    clauses.add(" ".join(m[0].upper().split()))
    return tuple(sorted(frames)), tuple(sorted(clauses)), tuple(sorted(messages))


def encode(raw):
    if isinstance(raw, str):
        raw = raw.encode()
    return struct.pack(">I", len(raw)) + raw


def compiler(inputs, files, production):
    frames, clauses, messages = inputs
    assert files and any(inputs)
    classes = Path(os.environ["DIAGNOSTIC_CLASSES"])
    java = [
        "java", "-Xmx" + os.environ.get("DIAGNOSTIC_HEAP", "6500m"),
        "-Xss4m", "-XX:ActiveProcessorCount=3", "-XX:+UseParallelGC", "-cp",
        os.pathsep.join([str(classes), os.environ["WHOLE_CLASSES"]]), "DiagnosticRules",
    ]
    with subprocess.Popen(java, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as p:
        for strings in (frames, clauses if len(clauses) == 1 else (), messages):
            p.stdin.write(struct.pack(">I", len(strings)))
            for s in strings:
                p.stdin.write(encode(s))
        p.stdin.write(struct.pack(">I", len(files)))
        for path, data in sorted(files.items()):
            p.stdin.write(encode(path))
            p.stdin.write(struct.pack(">I", int(production(path))))
            p.stdin.write(encode(data))
        p.stdin.close()
        counts, marks, inventory = {}, [], None
        for line in p.stdout:
            tag, *cols = line.decode().rstrip("\n").split("\t")
            if tag == "C":
                counts[cols[0]] = int(cols[1])
            elif tag == "W":
                marks.append(dict(zip(DETAIL, [cols[0], *map(int, cols[1:])], strict=True)))
            elif tag == "D":
                inventory = dict(zip(STATS, [*map(int, cols[:-1]), cols[-1]], strict=True))
            else:
                raise ValueError("unexpected worker response")
        if p.wait() or not inventory:
            raise RuntimeError("compiler failed")
    assert inventory["paths"] == len(files)
    return dict(inventory=inventory, counts=counts, marks=marks)


def flag(mark):
    return "clause" if mark["kind"] in ("assembly", "producer") else mark["kind"]


def tiers(rows, marks):
    by_id = {int(r[1]): i for i, r in enumerate(rows) if not r[1].startswith("u")}
    out = {k: np.zeros(len(rows), np.int8) for k in (*RULES, "including_tests")}
    for mark in marks:
        pos = by_id[mark["id"]]
        assert int(rows[pos][3]) == mark["production"]
        if mark["kind"] == "dispatch":
            a = out["including_tests"]
            a[pos] = max(a[pos], mark["tier"])
        if mark["production"]:
            a = out[flag(mark)]
            a[pos] = max(a[pos], mark["tier"])
    return out


def variants(scores, levels):
    assert np.isfinite(scores).all()
    base = worst(scores)
    for name, active in ARMS.items():
        tier = np.zeros(len(scores), np.int8)
        for k in active:
            v = levels[k]
            if name.startswith("flat_") and k in ("dispatch", "including_tests"):
                v = np.minimum(v, 1)
            tier = np.maximum(tier, v)
        yield name, tier, (len(scores) * tier.astype(np.int64) - base if tier.any() else scores)
