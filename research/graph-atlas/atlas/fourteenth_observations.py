"""Audit transformations of available Jira text without labels or new rankings."""

import csv
import gzip
import json
import os
import re
import subprocess
import sys
from pathlib import Path

from .fresh import build
from .ninth import descriptions, dest, pairs, repos, wave


def full_lines(text):
    """Same rule as the pinned build.lines, except for its last length cut."""
    for line in text.splitlines():
        level = build.LEVEL.search(line[:180])
        if not level or build.FRAME.search(line):
            continue
        if build.CLOCK.search(line[:180]) or (
            not line[: level.start()].strip(" []\t")
            and line[level.end() :].lstrip().startswith((":", "-", "]"))
        ):
            yield line


def save(path, rows):
    tmp = path.with_suffix(".writing")
    with tmp.open("w") as f:
        writer = csv.DictWriter(f, rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    tmp.replace(path)


def project(repo):
    from .diagnose import anchors, frame, frames
    from .typed import base, sg, tree

    fields = descriptions()
    os.chdir(base)
    graph = sg.Net(repo)
    rows = []
    for key, pair in pairs.items():
        if pair["repo"] != repo:
            continue
        text = fields[key]
        full = list(full_lines(text))
        accepted = list(build.lines(text))
        assert [x[:2000] for x in full] == accepted
        graph.update(tree(pair["parent"]))
        saved = json.loads(
            gzip.decompress((dest / "roots" / (key + ".gz")).read_bytes())
        )
        baseline = anchors(graph, accepted, None)
        stack = frames(graph, text)
        assert baseline == saved["anchors"] and stack == saved["stack"]
        traces = list(frame.finditer(text))
        r = {
            "issue": key,
            "repo": repo,
            "characters": len(text),
            "lines": len(text.splitlines()),
            "level_lines": sum(bool(build.LEVEL.search(x)) for x in text.splitlines()),
            "recognized": len(full),
            "log_chars": sum(map(len, full)),
            "lines_over_2000": sum(len(x) > 2000 for x in full),
            "chars_removed": sum(map(len, full)) - sum(map(len, accepted)),
            "frames": len(traces),
            "distinct_frames": len({m.groups() for m in traces}),
            "caused_by": len(re.findall(r"(?m)^\s*Caused by:", text)),
            "elisions": len(re.findall(r"(?m)^\s*\.\.\.\s+\d+\s+more\b", text)),
            "anchors": len(baseline),
            "stack": len(stack),
            "raw_positions": len(saved["lines"]),
            "limited_anchors": max(0, len(baseline) - 6),
            "limited_stack": max(0, len(stack) - 10),
        }
        assert full
        cache = {tuple(accepted): baseline}
        for name, variant in [
            ("uncapped", full),
            ("first", accepted[:1]),
            *[("limit" + str(n), [x[:n] for x in accepted]) for n in (64, 128, 512)],
        ]:
            # Truncation before level recognition would lose the entire record.
            # Only keep truncated lines still passing the pinned rule.
            lines = tuple(x for x in variant if list(build.lines(x)))
            if lines not in cache:
                cache[lines] = anchors(graph, list(lines), None)
            result = cache[lines]
            r[name] = len(result)
            r[name + "_lost"] = len(set(baseline) - set(result))
            r[name + "_new"] = len(set(result) - set(baseline))
            r[name + "_reordered"] = int(result != baseline)
        for n in (1, 5, 10):
            clipped = "\n".join(m[0] for m in traces[:n])
            retained = frames(graph, clipped)
            assert set(retained) <= set(stack)
            r["frames" + str(n)] = len(retained)
        rows.append(r)
    save(dest / ("obs-" + repo + ".csv"), rows)
    print(repo, len(rows), flush=True)


def main():
    assert wave == "fourteenth" and __debug__
    if len(sys.argv) > 2:
        assert sys.argv[2] in repos
        project(sys.argv[2])
        return
    rows = []
    for repo in repos:
        subprocess.run(
            [sys.executable, "-Bm", "atlas.fourteenth_observations", sys.argv[1], repo],
            check=True,
        )
        with (dest / ("obs-" + repo + ".csv")).open() as f:
            rows.extend(csv.DictReader(f))
    assert len(rows) == len(pairs) == 466 and {r["issue"] for r in rows} == pairs.keys()
    save(Path("whole/results/fourteenth/observations.csv"), rows)


if __name__ == "__main__":
    main()
