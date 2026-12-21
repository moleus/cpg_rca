"""Reuse the frozen observation-loss audit. No ranking or eligibility changes."""

import csv
import subprocess
import sys
from collections import Counter
from pathlib import Path

from .fourteenth_observations import dest, pairs, project, repos, save, wave
from .ninth import expected, projects


def main():
    assert __debug__ and wave in ("fifteenth", "sixteenth", "seventeenth") and len(repos) == projects
    if len(sys.argv) > 2:
        assert sys.argv[2] in repos
        project(sys.argv[2])
        return
    root = Path("whole/results") / wave
    for repo in repos:
        subprocess.run(
            [sys.executable, "-Bm", "atlas.fifteenth_quality", sys.argv[1], repo],
            check=True,
        )
    observed = []
    for repo in repos:
        with (dest / ("obs-" + repo + ".csv")).open() as f:
            observed.extend(csv.DictReader(f))
    assert len(observed) == expected and {r["issue"] for r in observed} == pairs.keys()
    with (root / "root-counts.csv").open() as f:
        refs = {r["issue"]: r for r in csv.DictReader(f)}
    for r in observed:
        ref = refs[r["issue"]]
        assert (
            r["anchors"] == ref["logger"]
            and r["stack"] == ref["stack"]
            and r["raw_positions"] == ref["frames"]
        )
    save(root / "observations.csv", observed)
    aggregate()


def aggregate():
    from whole.fourteenth_retention import interval
    from whole.fourteenth_tables import sign

    root = Path("whole/results") / wave
    with (root / "observations.csv").open() as f:
        observed = list(csv.DictReader(f))
    with (root / "eligibility.csv").open() as f:
        primary = {r["issue"] for r in csv.DictReader(f) if r["primary"] == "1"}
    assert len(observed) == expected
    if wave == "fifteenth":
        assert len(primary) == 8
    groups = {
        "intake": observed,
        "primary": [r for r in observed if r["issue"] in primary],
    }
    out = []
    for group, rows in groups.items():
        if not rows:
            continue
        sizes = Counter(r["repo"] for r in rows)
        for column, views in [
            ("anchors", ("first", "limit64", "limit128", "limit512", "uncapped")),
            ("stack", ("frames1", "frames5", "frames10")),
        ]:
            for view in views:
                effects = Counter()
                pairs = Counter()
                for r in rows:
                    before, after = int(r[column]) > 0, int(r[view]) > 0
                    effects[r["repo"]] += int(after) - int(before)
                    pairs[before, after] += 1
                lo, hi = interval(effects, sizes)
                out.append(
                    {
                        "group": group,
                        "n": len(rows),
                        "repos": len(sizes),
                        "feature": column,
                        "view": view,
                        "before": pairs[True, True] + pairs[True, False],
                        "after": pairs[True, True] + pairs[False, True],
                        "lost": pairs[True, False],
                        "gained": pairs[False, True],
                        "delta_pp": round(100 * sum(effects.values()) / len(rows), 3),
                        "lo_pp": lo,
                        "hi_pp": hi,
                        "p_project": sign(effects),
                    }
                )
    save(root / "retention.csv", out)


if __name__ == "__main__":
    main()
