"""Frozen diagnostics. Inputs exclude routing identifiers, reports and edits."""
import os
import re
import struct
import subprocess

import numpy as np

from atlas.diagnostic_rules import DETAIL, FRAME, NULL, STATS, encode
from atlas.sixteenth_predict import expanded
from whole.choice import HEADER, worst

TYPES = "Byte|Short|Integer|Long|Float|Double"
BOX = r"(?:java\.base/)?(?:java\.lang\.)?(" + TYPES + r")\b"
CAST = re.compile(r"\bClassCastException\b[^\n]*?(?<![\w.$])" + BOX +
                  r"\s+cannot be cast to\s+(?:class\s+)?" + BOX)
ARMS = ("base", "line_two", "line_only", "loop", "numeric", "swapped", "combined")
MOVED = ("moved_two", "moved_only")
FIELDS = ("frame", "ambiguousFrame", "loop", "notField", "field", "initialized", "assignment",
          "guarded", "parser", "objectParser", "direct", "ambiguousBranch", "typedBranch")


def screen(record):
    expanded(record)
    text = record["logs"] + record["headers"] + record["extra"]
    frames = set()
    if any(NULL.search(s) for s in text):
        frames = {m[1] for s in record["frames"] if (m := FRAME.search(s))}
    pairs = {a + ":" + b for s in text for a, b in CAST.findall(s) if a != b}
    return sorted(frames), sorted(pairs)


def compiler(spec, files, production):
    assert files and any(spec)
    cp = os.pathsep.join(os.environ[k] for k in ("LINE_CLASSES", "DIAGNOSTIC_CLASSES", "WHOLE_CLASSES"))
    args = ["java", "-Xmx6500m", "-Xss4m", "-XX:ActiveProcessorCount=3", "-XX:+UseParallelGC",
            "-cp", cp, "LineDiagnostics"]
    with subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as p:
        for strings in (*spec, ()):
            p.stdin.write(struct.pack(">I", len(strings)))
            for s in strings:
                p.stdin.write(encode(s))
        p.stdin.write(struct.pack(">I", len(files)))
        for path, data in sorted(files.items()):
            p.stdin.write(encode(path))
            p.stdin.write(struct.pack(">I", int(production(path))))
            p.stdin.write(encode(data))
        p.stdin.close()
        marks, stats, counts = [], {}, {}
        for line in p.stdout:
            tag, *cols = line.decode().rstrip("\n").split("\t")
            if tag == "C":
                assert cols[0] in FIELDS
                counts[cols[0]] = int(cols[1])
            elif tag == "W":
                marks.append(dict(zip(DETAIL, [cols[0], *map(int, cols[1:])], strict=True)))
            elif tag == "D":
                stats = dict(zip(STATS, [*map(int, cols[:-1]), cols[-1]], strict=True))
            else:
                raise ValueError("unexpected worker response")
        if p.wait() or not stats:
            raise RuntimeError("compiler failed")
    assert stats["paths"] == len(files)
    return marks, stats, counts


def tiers(rows, marks, moved=None):
    prod = np.array([r[3] == "1" for r in rows])
    def values(col):
        i = HEADER.index("all_" + col)
        return np.array([int(r[i]) for r in rows])
    exact = values("raw_exact")
    isolated = (values("raw_methods") < 0) & (values("deep_receiver") < 0)
    two = prod & (exact == 2)
    result = dict(base=np.zeros_like(prod), line_two=two, line_only=two & isolated)
    for k in ("loop", "numeric", "swapped"):
        result[k] = np.zeros_like(prod)
    for m in marks:
        i = m["id"] - 1
        assert m["kind"] in ("loop", "numeric", "swapped")
        assert i >= 0 and rows[i][1] == str(i+1) and prod[i] == m["production"]
        result[m["kind"]][i] = prod[i]
    result["combined"] = result["loop"] | result["numeric"]
    if moved is not None:
        assert len(moved) == len(rows)
        result["moved_two"] = prod & (moved == 2)
        result["moved_only"] = result["moved_two"] & isolated
    return result


def promote(scores, marked):
    assert len(scores) == len(marked) and np.isfinite(scores).all()
    return len(scores)*marked.astype(float) - worst(scores) if marked.any() else scores


def rank(scores, targets):
    if not len(targets):
        return 0
    return int(np.count_nonzero(scores >= np.max(scores[targets])))
