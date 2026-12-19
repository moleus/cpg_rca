"""Measure Jira evidence at the ingestion boundary and re-run the frozen template matcher."""

import gzip
import json
import os
import re
import sys
from pathlib import Path

from inference import save


def observed(text, build):
    records = []
    late = 0
    for i, line in enumerate(text.splitlines()):
        m = build.LEVEL.search(line)
        if not m or build.FRAME.search(line):
            continue
        if not list(build.lines(line)):
            # An extension of the timed branch only. Prose may satisfy this pattern.
            late += bool(build.CLOCK.search(line))
            continue
        c = build.CLOCK.search(line[:180])
        records.append((i, line, m.group() in {"ERROR", "FATAL"}, bool(c)))
    assert [r[1][:2000] for r in records] == list(build.lines(text)) and records
    errors = [i for i, _, err, _ in records if err]
    stamps = [i for i, _, _, timed in records if timed]
    loc = [r[0] for r in records]
    j = errors[0] if errors else None
    around = [r[1] for r in records if j is None or r[0] <= j]
    frame = re.compile(r"\b[\w.$]+\.[\w$<>]+\([\w$]+\.java:\d+\)")
    frames = [i for i, line in enumerate(text.splitlines()) if frame.search(line)]
    info = {
        "logs": len(records),
        "late": late,
        "clipped": sum(len(r[1]) > 2000 for r in records),
        "removed": sum(max(0, len(r[1]) - 2000) for r in records),
        "errors": len(errors),
        "timed": len(stamps),
        "before": int(j is not None and loc[0] < j),
        "after": int(j is not None and loc[-1] > j),
        "bracket": int(j is not None and loc[0] < j < loc[-1]),
        "clock_bracket": int(j in stamps and stamps[0] < j < stamps[-1]),
        "frame_bracket": int(
            bool(frames) and loc[0] < frames[0] and frames[-1] < loc[-1]
        ),
        "compressed": len(
            re.findall(r"(?m)^\s*\.{3}\s+\d+\s+(?:more|common frames omitted)\b", text)
        ),
    }
    lines = [r[1] for r in records]
    options = {
        "template": [q[:2000] for q in lines],
        "first": [lines[0][:2000]],
        "error": [q[:2000] for _, q, e, _ in records if e],
        "prefix": [q[:2000] for q in around],
        "uncut": lines,
    }
    return info, options


def extract(repo, target):
    from atlas.diagnose import anchors
    from atlas.fresh import build
    from atlas.ninth import descriptions, pairs
    from atlas.typed import base, root, sg, tree

    raw = descriptions()
    out = []
    os.chdir(base)
    g = sg.Net(repo)
    g.state_cache = {}
    for k, row in pairs.items():
        if row["repo"] != repo:
            continue
        info, options = observed(raw[k], build)
        assert info["logs"] == int(row["logs"])
        g.update(tree(row["parent"]))
        saved = json.loads(
            gzip.decompress((root / "remote" / repo / (k + ".gz")).read_bytes())
        )
        cache = {(): []}
        predicted = {}
        for name, lines in options.items():
            key = tuple(lines)
            if key not in cache:
                cache[key] = anchors(g, lines, None)
            predicted[name] = cache[key]
        assert predicted["template"] == saved["all_logs"], k
        variants = target.parent / "variants"
        variants.mkdir(exist_ok=True)
        (variants / (k + ".json")).write_text(
            json.dumps(
                {label: items[:6] for label, items in predicted.items()}, sort_keys=True
            )
        )
        gold = set(saved["gold"])
        result = dict(issue=k, repo=repo, **info)
        for name, candidates in predicted.items():
            result[name + "_methods"] = len(candidates)
            result[name + "_new"] = len(set(candidates) - set(predicted["template"]))
            result[name + "_changed"] = int(candidates[:6] != predicted["template"][:6])
            result[name + "_rank"] = next(
                (i for i, q in enumerate(candidates, 1) if q in gold), 0
            )
        out.append(result)
    assert out
    save(target, out)
    print(repo, len(out), sum(r["logs"] for r in out), flush=True)


if __name__ == "__main__":
    extract(sys.argv[2], Path(sys.argv[3]).resolve())
