"""Follow potential property writers from readers, keeping the whole candidate order."""

import re
from collections import defaultdict

import numpy as np

from whole.path_mass import worst

QUALIFIED = re.compile(r"\b((?:[a-z][A-Za-z0-9_]*\.){2,}[A-Z][A-Za-z0-9_]*)\b")
BREAK = re.compile(rb"\r\n?|\n")
ACCESS = re.compile(rb"\b(get|is|has|set|with|put|add|remove|clear)([A-Z][a-zA-Z0-9_$]*)\s*\(")
MEMBER = re.compile(rb"\b(?:this|super)\s*\.\s*([a-zA-Z_$][\w$]*)\s*(\+=|-=|=(?!=)|\+\+|--|\(|)")
KEY = re.compile(rb'\b(get|containsKey|getOrDefault|put|putIfAbsent|remove|setProperty|getProperty)'
                 rb'\s*\(\s*("[A-Za-z0-9_.:/-]+"|[A-Z][A-Z_0-9]+)\s*[,)]')
CONTAINER = re.compile(rb'\b([a-zA-Z_$][\w$]*)\s*\.\s*(values|keySet|entrySet|iterator|size|isEmpty|get|'
                       rb'containsKey|contains|add|addAll|put|putAll|remove|removeAll|clear|replace|set)\s*\(')
READ = {b"get", b"is", b"has", b"containsKey", b"getOrDefault", b"getProperty", b"values",
        b"keySet", b"entrySet", b"iterator", b"size", b"isEmpty", b"contains"}
ARMS = ("soft", "qualified", "writers", "shifted", "state")
PRIMARY_MODEL = "state"


def qualified(files, logs):
    suffixes = {s.replace(".", "/") + ".java" for line in logs for s in QUALIFIED.findall(line)}
    names = set()
    for suffix in sorted(suffixes):
        match = [p for p in files if p == suffix or p.endswith("/" + suffix)]
        if len(match) == 1:
            names.add(match[0])
    return names


def ends(blob, file_id):
    readers, writers = set(), set()
    for verb, name in ACCESS.findall(blob):
        (readers if verb in READ else writers).add(("access", name))
    for verb, name in KEY.findall(blob):
        (readers if verb in READ else writers).add(("key", name))
    for name, op in MEMBER.findall(blob):
        if op != b"(":
            (writers if op else readers).add((file_id, name))
    for name, verb in CONTAINER.findall(blob):
        (readers if verb in READ else writers).add((file_id, name))
    return sorted(readers, key=repr), sorted(writers, key=repr)


def support(rows, files, baseline, direct, paths):
    n = len(rows)
    groups = defaultdict(list)
    marked = np.zeros(n, dtype=bool)
    allowed = np.zeros(n, dtype=bool)
    for i, row in enumerate(rows):
        if len(row) != 25 or row[0] or row[3] not in ("0", "1") or row[15] not in ("0", "1", "2", "3"):
            raise ValueError("anonymous inventory")
        if i >= direct:
            if not row[1].startswith("u"):
                raise ValueError("unmatched row")
            continue
        if row[1] != str(i + 1):
            raise ValueError("ID alignment")
        path, tail = row[2].rsplit(":", 1)
        lo, hi = map(int, tail.split(" ", 1)[0].split("-"))
        groups[path].append((i, lo, hi))
        marked[i] = path in paths and row[3] == "1"
        allowed[i] = row[3] == "1" and row[15] == "0"

    credit = np.zeros(n, dtype=np.float64)
    paired = np.zeros(n, dtype=np.int64)
    links = defaultdict(lambda: [[], []])
    bad = 0
    for owner, (path, spans) in enumerate(groups.items()):
        lines = BREAK.split(files[path])
        for i, lo, hi in spans:
            if not 0 < lo <= hi <= len(lines):
                bad += 1
                continue
            reads, writes = ends(b"\n".join(lines[lo - 1:hi]), owner)
            mass = 1.0 if rows[i][15] != "0" else (6.0 / (5 + int(baseline[i]))) ** 2
            for key in reads:
                links[key][0].append((i, mass / len(reads)))
            if allowed[i]:
                for key in writes:
                    links[key][1].append(i)
    for reads, writes in links.values():
        if reads and writes:
            by_id = dict(reads)
            total = sum(by_id.values())
            for i in writes:
                peers = len(reads) - int(i in by_id)
                if peers:
                    paired[i] += peers
                    credit[i] += (total - by_id.get(i, 0.0)) / (peers * len(writes))
    return marked, allowed, np.rint(credit * 1e10).astype(np.int64), paired, bad


def combine(rows, files, logs, baseline, distance):
    n = len(rows)
    pos = np.asarray(baseline)
    d = np.asarray(distance)
    if (pos.shape != (n,) or pos.dtype.kind != "i" or not np.array_equal(worst(-pos), pos)
            or d.ndim != 2 or d.shape[0] != 2 or d.dtype.kind != "i" or not 0 < d.shape[1] <= n
            or np.any((d < -1) | (d == 0))):
        raise ValueError("rank or graph")
    depth = d[0]
    paths = qualified(files, logs)
    typed, allowed, credit, pairs, missing = support(rows, files, pos, len(depth), paths)
    remote = allowed.copy()
    remote[:len(depth)] &= (depth < 0) | (depth >= 3)
    soft = -np.log(5.0 + pos.astype(np.float64)) + np.log(2.0) * remote
    bonus = np.log(1.0 + 5.0 * credit / max(1, credit.max()))
    wrong = np.roll(bonus, n // 2) * allowed
    owner = 2.0 * typed
    raw = (soft, soft + owner, soft + bonus, soft + owner + wrong, soft + owner + bonus)
    scores = {a: np.rint(v * 1e9).astype(np.int64) for a, v in zip(ARMS, raw, strict=True)}
    return scores, typed, credit, pairs, missing
