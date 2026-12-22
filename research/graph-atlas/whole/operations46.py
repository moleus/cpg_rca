"""Compare ordered operation names across files without using a report ID or fix."""
import re
from collections import defaultdict

import numpy as np

TOKEN = re.compile(r"[A-Z]+(?=[A-Z][a-z]|\d|[^a-zA-Z]|$)|[A-Z]?[a-z]+|[0-9]+")
GROUPS = (
    "add create insert register deploy install",
    "remove delete drop unregister undeploy uninstall",
    "enable start activate open",
    "disable stop deactivate close",
    "write save persist store",
    "read get fetch load",
    "edit modify update change",
    "check validate verify",
    "parse decode deserialize",
    "format encode serialize",
)
ACTION = {w: g.split()[0] for g in GROUPS for w in g.split()}
ARMS = ("literal", "operation", "object", "rotate", "bounded")


def name(key):
    path, tail = key.rsplit(":", 1)
    raw = tail.split(" ", 1)[1]
    words = tuple(s.lower() for s in TOKEN.findall(raw))
    if len(words) < 3 or len(words[0]) < 2 or not raw[0].islower():
        return path, ()
    if len(set(words[1:3])) < 2 or any(w.isdecimal() for w in words[:3]):
        return path, ()
    return path, words


def signals(rows):
    roots = defaultdict(list)
    candidates = []
    eligible = []
    for i, row in enumerate(rows):
        if not row[1].isdecimal():
            continue
        role = int(row[15])
        if role & 1:
            path, words = name(row[2])
            if words:
                roots[words[1:3]].append((path, words))
        elif role == 0 and int(row[3]):
            eligible.append(i)
    flags = np.zeros((4, len(rows)), dtype=np.int8)
    if roots:
        for i in eligible:
            path, words = name(rows[i][2])
            if words and words[1:3] in roots:
                candidates.append((i, path, words))
    for i, path, words in candidates:
        for other, source in roots[words[1:3]]:
            if other == path:
                continue
            n = min(len(words), len(source))
            if words[1:n] != source[1:n]:
                continue
            flags[2, i] = 1
            if ACTION.get(words[0], words[0]) == ACTION.get(source[0], source[0]):
                flags[1, i] = 1
            if words[0] == source[0]:
                flags[0, i] = 1
    flags[3, eligible] = np.roll(flags[1, eligible], len(eligible) // 2)
    assert np.all(flags[0] <= flags[1]) and np.all(flags[1] <= flags[2])
    assert flags[3].sum() == flags[1].sum()
    return flags


def score(rows, baseline):
    assert len(rows) == len(baseline) and baseline.min() > 0 and baseline.max() <= len(rows)
    flags = signals(rows)
    scale = len(rows) + 1
    order = -baseline.astype(np.int64)
    values = {a: order + scale * flag.astype(np.int64)
              for a, flag in zip(ARMS[:-1], flags, strict=True)}
    values["bounded"] = order + 2 * scale * (baseline <= 8) + scale * flags[1].astype(np.int64)
    return flags, values
