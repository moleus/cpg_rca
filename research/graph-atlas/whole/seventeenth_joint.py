"""Descriptive paired sensitivity from published observations only. No ranking."""

import sys
from collections import Counter
from pathlib import Path

from fifteenth_verify import BASE, keyed, write
from fourteenth_retention import interval
from fourteenth_tables import sign

SIZES = {"fourteenth": 466, "fifteenth": 91, "sixteenth": 27, "seventeenth": 81}
CUTS = {"all": ("anchors", "stack"), "first": ("first", "frames1"),
        "short": ("limit128", "frames5")}


def load():
    seen, repos, rows = set(), set(), []
    for wave, n in SIZES.items():
        obs = keyed(BASE / wave / "observations.csv")
        flags = keyed(BASE / wave / "eligibility.csv")
        overlap = keyed(BASE.parents[1] / "results" / (wave + "-overlap.csv"))
        assert len(obs) == n and obs.keys() == flags.keys() == overlap.keys()
        projects = {r["repo"] for r in obs.values()}
        assert not repos.intersection(projects) and not seen.intersection(obs)
        repos.update(projects)
        seen.update(obs)
        for k, r in sorted(obs.items()):
            o = overlap[k]
            assert r["repo"] == o["repo"] == flags[k]["repo"]
            prior = any(o[c] for c in ("raw", "words", "source"))
            within = any(o["within_" + c] for c in ("raw", "words", "source"))
            assert int(flags[k]["clean"]) == int(not prior)
            record = dict(wave=wave, issue=k, repo=r["repo"], no_repeat=int(not prior and not within))
            for view, (a, b) in CUTS.items():
                record[view] = int(int(r[a]) + int(r[b]) > 0)
            rows.append(record)
    assert len(seen) == 665 and len(repos) == 44
    return rows


def contrasts(rows):
    for group in (*SIZES, "pooled", "no_repeat"):
        subset = [r for r in rows if r["wave"] == group or group == "pooled" or
                  (group == "no_repeat" and r["no_repeat"])]
        sizes = Counter(r["repo"] for r in subset)
        for view in ("first", "short"):
            changes, pairs = Counter(), Counter()
            for r in subset:
                a, b = r["all"], r[view]
                changes[r["repo"]] += b - a
                pairs[a, b] += 1
            lo, hi = interval(changes, sizes)
            delta = sum(changes.values())
            omit = [(delta - v) / (len(subset) - sizes[k]) for k, v in changes.items()]
            yield dict(group=group, view=view, reports=len(subset), repos=len(sizes),
                       before=pairs[1, 0] + pairs[1, 1], after=pairs[0, 1] + pairs[1, 1],
                       lost=pairs[1, 0], gained=pairs[0, 1],
                       negative=sum(d < 0 for d in changes.values()),
                       positive=sum(d > 0 for d in changes.values()),
                       delta_pp=round(100 * delta / len(subset), 3),
                       lo_pp=lo, hi_pp=hi, p_project=sign(changes),
                       loo_min_pp=round(100 * min(omit), 3), loo_max_pp=round(100 * max(omit), 3))


if __name__ == "__main__":
    assert __debug__
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else BASE / "seventeenth"
    rows = load()
    write(out / "joint.csv", list(contrasts(rows)))
    print("verified", len(rows), "observations from", len({r["repo"] for r in rows}), "projects")
