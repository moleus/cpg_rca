"""Estimate file relevance from earlier changes, using the incident observation alone."""

import hashlib
import math
import re
import subprocess
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

import numpy as np

from whole.body_signal import symbols

DAY = 86400
CODE = re.compile(r"\b[A-Z][A-Z_0-9]+-\d+\b", re.IGNORECASE)
EXCLUDE = re.compile(r"\b(?:CVE|security|vulnerabilit\w*|exploit\w*|attack\w*)\b", re.IGNORECASE)
ARMS = ("archive", "rotated", "activity", "archiveOnly")


def epoch(text):
    dt = datetime.fromisoformat(text)
    if dt.utcoffset() is None:
        raise ValueError("report timezone required")
    return math.floor(dt.timestamp())


def git(repo, *args):
    return subprocess.check_output(["git", "-C", repo, "--no-replace-objects", "-c",
                                    "log.showSignature=false", *args])


def records(raw):
    if not raw:
        return
    parts = raw.split(b"\0")
    assert parts[0] == parts[-1] == b""
    i = 1
    seen = set()
    while i < len(parts):
        sha, committed, authored, subject = parts[i:i+4]
        assert re.fullmatch(b"[0-9a-f]{40}", sha) and sha not in seen
        seen.add(sha)
        i += 4
        paths = []
        while parts[i]:
            p = parts[i]
            if not paths:
                assert p.startswith(b"\n")
                p = p[1:]
            assert p.endswith(b".java")
            paths.append(p.decode("utf-8", "surrogateescape"))
            i += 1
        assert len(paths) == len(set(paths))
        i += 1
        yield sha, int(committed), int(authored), subject.decode("utf-8", "replace"), paths
    assert i == len(parts)


def archive(root, pin, clock):
    repo = Path(root) / (pin["repo"] + ".git")
    assert re.fullmatch("[a-f0-9]{40}", pin["parent"])
    assert git(repo, "rev-parse", "--is-shallow-repository") == b"false\n"
    assert git(repo, "rev-parse", pin["parent"] + "^{tree}").decode().strip() == pin["tree"]
    return git(repo, "log", "--first-parent", "--diff-merges=first-parent", "--no-renames",
               "--no-textconv", "--no-ext-diff", "--no-color", "--no-notes", "--no-decorate",
               "--format=%x00%H%x00%ct%x00%at%x00%s", "--name-only", "-z",
               f"--since-as-filter=@{clock - 730 * DAY - 1}", pin["parent"], "--", "*.java")


def filter_history(raw, clock, key):
    counts = {"records": 0, "clockSkip": 0, "keySkip": 0, "topicSkip": 0, "empty": 0, "used": 0}
    docs = []
    digest = hashlib.sha256()
    for sha, c, a, subject, paths in records(raw):
        counts["records"] += 1
        if not (clock - 730 * DAY <= c < clock - 30 * DAY and 0 < a < clock - 30 * DAY):
            counts["clockSkip"] += 1
        elif key.upper() in subject.upper():
            counts["keySkip"] += 1
        elif EXCLUDE.search(subject):
            counts["topicSkip"] += 1
        elif not paths:
            counts["empty"] += 1
        else:
            counts["used"] += 1
            digest.update(sha)
            docs.append(((clock - c) / DAY, symbols(CODE.sub(" ", subject)), paths))
    assert counts["records"] == sum(counts.values()) - counts["records"]
    counts["selection"] = digest.hexdigest()
    return counts, docs


def query(obs):
    return set().union(*(symbols(CODE.sub(" ", line)) for group in obs for line in group))


def support(docs, terms):
    n = len(docs)
    counts = Counter(w for _, text, _ in docs for w in text)
    weight = {w: math.log((n + 1) / (c + 1))**2 for w, c in counts.items()}
    norm = math.fsum(weight[w] for w in terms if w in counts)
    similar = []
    for _, text, _ in docs:
        mass = math.fsum(weight[w] for w in text)
        overlap = math.fsum(weight[w] for w in text & terms)
        similar.append(overlap / math.sqrt(mass * norm) if mass and norm else 0)
    vectors = defaultdict(lambda: [0., 0., 0.])
    for j, (age, _, paths) in enumerate(docs):
        factor = 2 ** (-age / 365) / math.sqrt(len(paths))
        for path in paths:
            v = vectors[path]
            v[0] += factor * similar[j]**2
            v[1] += factor * similar[(j + n // 2) % n]**2
            v[2] += factor
    return vectors, sum(x > 0 for x in similar), len(terms & counts.keys())


def bonuses(rows, direct, vectors):
    raw = np.zeros((3, len(rows)), dtype=np.float64)
    eligible = Counter()
    paths = {}
    for i, row in enumerate(rows):
        if len(row) != 25 or row[0] or row[3] not in ("0", "1") or row[15] not in ("0", "1", "2", "3"):
            raise ValueError("unexpected method record")
        if i >= direct:
            assert row[1].startswith("u")
            continue
        assert int(row[1]) == i + 1
        if row[3] == "1" and row[15] == "0":
            path, _ = row[2].rsplit(":", 1)
            eligible[path] += 1
            paths[i] = path
    for i, path in paths.items():
        if path in vectors:
            raw[:, i] = vectors[path]
            raw[:, i] /= math.sqrt(eligible[path])
    peak = np.maximum(raw.max(axis=1), 1e-14)
    value = np.rint(1e8 * raw / peak[:, None]).astype("<i4")
    assert not np.any(value < 0)
    return value, len(eligible), sum(vectors[f][0] > 0 for f in eligible if f in vectors), paths


def within_file(paths, reference):
    groups = defaultdict(list)
    for i, path in paths.items():
        groups[path].append(i)
    bounds = np.zeros(len(reference), dtype="<i4")
    for group in groups.values():
        ranks = reference[group]
        bounds[group] = np.searchsorted(np.sort(ranks), ranks, side="right")
    return bounds


def scores(ref, value):
    assert np.all(ref >= 1)
    prior = -np.log(5. + ref)
    return {**{k: np.rint(1e9 * (prior + math.log(20) * delta / 1e8)).astype("<i8")
               for k, delta in zip(ARMS[:3], value, strict=True)}, "archiveOnly": value[0]}
