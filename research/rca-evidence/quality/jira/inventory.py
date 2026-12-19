"""Measure omissions before ranking. Never store report text in the repository."""

import csv
import gzip
import io
import json
import os
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = Path(os.environ.get("RCA_EVIDENCE", HERE.parents[1]))
APACHE = BASE / "apache"
DEEP = BASE / "deep"
FRESH = DEEP / "fresh"
SOURCES = ((APACHE, "apache"), (APACHE / "validation", "validation"), (FRESH, "fresh"))
sys.path.insert(0, str(APACHE))
import build

THROW = re.compile(
    r"\b(?:[\w$]+\.)*(?:[A-Z][\w$]*(?:Exception|Error|Throwable)|Exception|Throwable)\b"
)
CAUSE = re.compile(r"\b(?:Caused by|Suppressed):\s*\S")
MORE = re.compile(
    r"(?:\.{3}|…)\s*\d+\s+(?:more|common frames omitted)\b", re.IGNORECASE
)
GAP = re.compile(r"(?m)^\s*[\[({]?(?:\.{3,}|…)[\])}]?\s*$")
OMIT = re.compile(
    r"\b(?:truncated|truncating|redacted|snipped|omitted|abridged)\b", re.IGNORECASE
)
ALT_FRAME = re.compile(
    r"\bat [\w.$/]+\((?:Native Method|Unknown Source|[^()]+\.java)\)"
)
ALT_LEVEL = re.compile(
    r"\b(?:TRACE|DEBUG|INFO|WARN(?:ING)?|ERROR|FATAL|SEVERE|NOTICE|CRITICAL)\b",
    re.IGNORECASE,
)
LOGGER = re.compile(
    r"(?:\b(?:[a-z_$][\w$]*\.){2,}[A-Z][\w$]*\b|\b[A-Z][\w$]*\.java:\d+)"
)
LEADING = re.compile(
    r"^\s*\[?(?:TRACE|DEBUG|INFO|WARN(?:ING)?|ERROR|FATAL|SEVERE|NOTICE|CRITICAL)\b"
)
TEXT = re.compile("[a-zA-Z]{2,80}")


def read(path):
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt") as f:
        return list(csv.DictReader(f))


def write(path, rows):
    data = iter(rows)
    first = next(data)
    with (
        io.TextIOWrapper(gzip.GzipFile(filename=str(path), mode="wb", mtime=0))
        if path.suffix == ".gz"
        else path.open("w")
    ) as f:
        writer = csv.DictWriter(f, fieldnames=first.keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerow(first)
        writer.writerows(data)


def source(root):
    for folder, cache in SOURCES:
        issues = {r["issue"]: r for r in read(folder / "issues.csv")}
        projects = {k.split("-")[0] for k in issues}
        strict = {
            r["issue"]: r for r in read(folder / "links.csv") if r["strict"] == "1"
        }
        for path in sorted((root / cache / "jira").glob("*/*.json")):
            for entry in json.loads(path.read_bytes())["issues"]:
                key, fields = entry["key"], entry["fields"]
                if key.split("-")[0] not in projects:
                    continue
                issue = issues.pop(key)
                assert build.digest(fields) == issue["fields_sha256"], key
                if key in strict:
                    yield issue, strict.pop(key), fields["description"] or ""
        assert not issues and not strict


def signals(desc):
    lines = desc.splitlines()
    kept = []
    full = []
    frames = []
    excs = []
    extra = []
    stack = []
    counts = Counter()
    for s in lines:
        if not s.strip():
            continue
        counts["lines"] += 1
        has_frame = bool(build.FRAME.search(s))
        has_ex = bool(THROW.search(s) or CAUSE.search(s))
        counts["throw_lines"] += int(has_ex)
        level = build.LEVEL.search(s[:180])
        time = build.CLOCK.search(s[:180])
        candidate = level and (
            time
            or (
                not s[: level.start()].strip(" []\t")
                and s[level.end() :].lstrip().startswith((":", "-", "]"))
            )
        )
        if has_frame:
            frames.append(s)
            stack.append(s)
            counts["mixed"] += int(bool(candidate))
        if candidate and not has_frame:
            full.append(s)
            kept.append(s[:2000])
            counts["clipped"] += int(len(s) > 2000)
            counts["cut_chars"] += max(0, len(s) - 2000)
            counts["throw_kept"] += int(
                bool(THROW.search(s[:2000]) or CAUSE.search(s[:2000]))
            )
            counts["timed"] += int(bool(time))
            counts["build_like"] += int(
                bool(re.match(r"^\s*\[(?:ERROR|WARNING|INFO)\]", s))
            )
        else:
            if has_ex and not has_frame:
                excs.append(s)
                stack.append(s)
            if has_frame:
                continue
            alt = ALT_LEVEL.search(s[:360])
            if alt and (
                build.CLOCK.search(s[:360])
                or (LEADING.search(s) and LOGGER.search(s[:360]))
            ):
                extra.append(s)
                if time:
                    reason = "other_level"
                elif build.CLOCK.search(s[:360]):
                    reason = "later"
                else:
                    reason = "bare_logger"
                counts[reason] += 1
            if build.LEVEL.search(s):
                counts["other_upper"] += 1
    assert kept == list(build.lines(desc))
    row = {
        "chars": len(desc),
        "lines": counts["lines"],
        "events": len(kept),
        "unique": len(set(kept)),
        "selected_chars": sum(map(len, kept)),
        "timed": counts["timed"],
        "build_like": counts["build_like"],
        "frame_lines": len(frames),
        "frames": len(build.FRAME.findall(desc)),
        "alt_frame": len(ALT_FRAME.findall(desc)),
        "throw_lines": counts["throw_lines"],
        "throw_kept": counts["throw_kept"],
        "throw_out": len(excs),
        "causes": len(CAUSE.findall(desc)),
        "causes_kept": sum(len(CAUSE.findall(s)) for s in kept),
        "more": len(MORE.findall(desc)),
        "gap": int(bool(GAP.search(desc))),
        "omit": int(bool(OMIT.search(desc))),
        "clipped": counts["clipped"],
        "cut_chars": counts["cut_chars"],
        "mixed": counts["mixed"],
        "extra": len(extra),
        "other_level": counts["other_level"],
        "later": counts["later"],
        "bare_logger": counts["bare_logger"],
        "other_upper": counts["other_upper"],
    }
    q = {
        "selected": kept,
        "uncapped": full,
        "expanded": kept + extra,
        "frame_only": frames,
        "plus_frame": kept + frames,
        "plus_throw": kept + excs,
        "diagnostic": kept + stack,
        "description": [desc],
        "first": kept[:1],
    }
    return row, q


def exposure(hints):
    # Diagnostic only. Neither paths nor these flags enter any retrieval query.
    targets = defaultdict(set)
    for folder, _ in SOURCES:
        for r in read(folder / "targets.csv"):
            targets[r["issue"]].add(r["path"].split("/")[-1])
    out = []
    for repo in sorted(hints):
        info = hints[repo]
        keys = sorted(info)
        for key, donor in zip(keys, keys[1:] + keys[:1]):
            actual = targets[key]
            names = info[key]
            assert actual and key != donor
            out.append(
                {
                    "issue": key,
                    "first_frame_match": int(names[0] in actual),
                    "frame_match": int(bool(actual.intersection(names))),
                    "donor_match": int(bool(actual.intersection(info[donor]))),
                }
            )
    return sorted(out, key=lambda r: r["issue"])


def scan(root):
    sample = {
        r["key"]: r for folder in (DEEP, FRESH) for r in read(folder / "sample.csv")
    }
    data = []
    queries = {}
    hints = defaultdict(dict)
    for issue, link, desc in source(root):
        key = issue["issue"]
        repo = link["repo"]
        row, q = signals(desc)
        assert row["events"] == int(issue["log_lines"]) and row["frames"] == int(
            issue["frames"]
        )
        split = sample[key]["split"] if key in sample else "-"
        data.append(
            dict(issue=key, repo=repo, split=split, java_m=link["java_m"], **row)
        )
        if split in ("fresh", "test"):
            queries[key] = q
        if row["frames"]:
            # Parse only recognized frames. Empty string for unparseable names.
            hints[repo][key] = [
                hit[1] if (hit := re.search(r"([\w$]+\.java):\d+\)$", frame)) else ""
                for frame in build.FRAME.findall(desc)
            ]
        if key in queries:
            # Secondary controls after comparing complete frame lines.
            frames = build.FRAME.findall(desc)
            names = hints[repo][key] if frames else []
            q["frame_tokens"] = q["selected"] + frames
            q["frame_files"] = q["selected"] + [f.removesuffix(".java") for f in names]
            q["first_frame"] = q["selected"] + frames[:1]
            q["throw_tokens"] = q["selected"] + THROW.findall(desc)
            q["minimal"] = q["frame_tokens"] + THROW.findall(desc)
    assert len(data) == 34683 and len(queries) == 2060
    assert {r["issue"] for r in data if r["split"] != "-"} == sample.keys()
    for repo in sorted({r["repo"] for r in data}):
        keys = sorted(
            r["issue"]
            for r in data
            if r["repo"] == repo and r["issue"] in queries and r["frames"]
        )
        for a, b in zip(keys, keys[1:] + keys[:1]):
            assert a != b
            queries[a]["sham"] = queries[a]["selected"] + queries[b]["frame_only"]
    for q in queries.values():
        q.setdefault("sham", q["selected"])
    return sorted(data, key=lambda x: x["issue"]), queries, hints


def query_file(path, queries):
    cols = list(next(iter(queries.values())))
    with path.open("w") as stream:
        print("issue", *cols, sep="\t", file=stream)
        for key, q in sorted(queries.items()):
            print(
                key,
                *(" ".join(TEXT.findall(" ".join(q[tag]))) for tag in cols),
                sep="\t",
                file=stream,
            )
