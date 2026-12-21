"""Descriptive post-ranking comparisons. Do not select candidates or refit scores."""

import csv
from collections import Counter

from atlas.alternative_primary import WAVES, tables
from atlas.alternative_sites import RESULT, csvout

comparisons = (
    ("initialized", "checked"),
    ("checked", "walk24"),
    ("walk24", "walk"),
    ("checked", "walk"),
    ("walk", "pair"),
    ("walk", "union"),
    ("initialized", "pair_distance"),
    ("initialized", "pair_value"),
    ("initialized", "pair_noncaller"),
)


def read(name):
    with (RESULT / (name + ".csv")).open() as f:
        return list(csv.DictReader(f))


def hit(r, k):
    return int(1 <= int(r[k]) <= 10)


def projects(cases):
    out = []
    for w in WAVES:
        counts = Counter(r["repo"] for r in tables(w))
        for repo, n in sorted(counts.items()):
            rows = [r for r in cases if r["repo"] == repo and r["wave"] == w]
            out.append(
                {
                    "wave": w,
                    "repo": repo,
                    "intake": n,
                    "primary": len(rows),
                    "pool": sum(int(r["pool"]) for r in rows),
                    "mapped": sum(int(r["mapped"]) for r in rows),
                    "with_sites": sum(int(r["pair_roots"]) > 0 for r in rows),
                    **{
                        k: sum(hit(r, k) for r in rows) if rows else ""
                        for k in (
                            "initialized",
                            "supplied",
                            "unchecked",
                            "checked",
                            "walk24",
                            "walk",
                            "pair",
                            "union",
                            "pair_distance",
                            "pair_value",
                            "pair_noncaller",
                        )
                    },
                }
            )
    assert (
        len(out) == 71
        and sum(r["primary"] for r in out) == 232
        and sum(r["intake"] for r in out) == 1443
    )
    assert sum(r["primary"] > 0 for r in out) == 43
    csvout(RESULT / "projects.csv", out)


def main():
    cases = read("cases")
    projects(cases)
    scores = {(r["issue"], r["model"]): r for r in read("thresholds")}
    paired = {(r["group"], r["reference"], r["model"]): r for r in read("paired")}
    shifts = []
    effects = []
    for group, waves in (("historical", WAVES[:-1]), ("fourteenth", WAVES[-1:])):
        subset = [r for r in cases if r["wave"] in waves]
        for old, new in comparisons:
            counts = Counter()
            for r in subset:
                issue = r["issue"]
                before = scores[issue, old]
                after = scores[issue, new]
                assert int(r["mapped"]) > 0
                x = float(before["best_score"])
                y = float(after["best_score"])
                a = int(before["edit_bonuses"])
                b = int(after["edit_bonuses"])
                delta = hit(r, new) - hit(r, old)
                counts["gain"] += delta == 1
                counts["loss"] += delta == -1
                counts["bonused_before"] += a > 0
                counts["bonused_after"] += b > 0
                counts["first_edit_bonus"] += not a and b > 0
                counts["first_bonus_hits"] += not a and b > 0 and hit(r, new)
                counts["first_bonus_gains"] += not a and b > 0 and delta == 1
                counts["best_score_up"] += y > x
                counts["best_score_down"] += y < x
                counts["gain_same_best"] += delta == 1 and x == y
                counts["loss_same_best"] += delta == -1 and x == y
                counts["better_still_missed"] += y > x and not hit(r, new)
                counts["was_hit_or_bonus_after"] += bool(hit(r, "initialized") or b)
                counts["hit_after"] += hit(r, new)
                # All variants award nonnegative increments to the same prior.
                assert not hit(r, new) or hit(r, "initialized") or b
                if delta:
                    shifts.append(
                        {
                            "wave": r["wave"],
                            "issue": issue,
                            "repo": r["repo"],
                            "old": old,
                            "new": new,
                            "delta": delta,
                            "pair_roots": r["pair_roots"],
                            "old_rank": r[old],
                            "new_rank": r[new],
                            "old_best": x,
                            "new_best": y,
                            "before_id": before["best_id"],
                            "after_id": after["best_id"],
                            "before_tenth": before["tenth_score"],
                            "after_tenth": after["tenth_score"],
                            "before_tie_end": before["tenth_last"],
                            "after_tie_end": after["tenth_last"],
                        }
                    )
            ref = paired[group, old, new]
            for k in ("gain", "loss"):
                assert int(ref[k]) == counts[k]
            effects.append(
                {
                    "group": group,
                    "reports": len(subset),
                    "reference": old,
                    "model": new,
                    **counts,
                }
            )
    csvout(RESULT / "effects.csv", effects)
    csvout(RESULT / "transitions.csv", shifts)


if __name__ == "__main__":
    main()
