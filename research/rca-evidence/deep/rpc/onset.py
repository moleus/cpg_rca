"""Diagnose the 90-second failure: time to symptom, sample size or pre-window?"""

from collections import Counter
import math, sys, statistics
from concurrent.futures import ProcessPoolExecutor
from train_source import cases
from train_calls import CACHE
from source import save, CODE
from transfer import winner, table
from sampling import groups, values
import numpy as np


def measure(job):
    k, ds, target, *_ = job
    calls = groups(CACHE / (k + ".parquet"))
    rows = []
    for end in (30, 60, 90, 105, 120, 135, 150, 180, 210, 240, 270, 300):
        for before in sorted({end, 300}):
            for minimum in [5, 20]:
                rank = {s: {} for s in ["p95", "linked_p95", "mean", "linked_mean"]}
                counts = {}
                ratio = {}
                for name, (ts, d, c) in calls.items():
                    lo, mid, hi = np.searchsorted(
                        ts, np.array([-before, 0, end]) * 1000000
                    )
                    counts[name] = (mid - lo, hi - mid)
                    if min(counts[name]) < minimum:
                        continue
                    a = values(d[lo:mid], c[lo:mid])
                    b = values(d[mid:hi], c[mid:hi])
                    for stat, v in zip(rank, (b + 1) / (a + 1)):
                        rank[stat][name] = max(0, float(v) - 1)
                        if name == target:
                            ratio[stat] = float(v)
                pre, post = counts.get(target, (0, 0))
                row = dict(
                    case=k,
                    dataset=ds,
                    scenario=k.rsplit("_", 1)[0],
                    before=before,
                    after=end,
                    minimum=minimum,
                    eligible=len(rank["p95"]),
                    pre_target=pre,
                    post_target=post,
                    available=int(min(pre, post) >= minimum),
                )
                for stat, by_service in rank.items():
                    row[stat] = winner(by_service, target)
                    row["factor_" + stat] = ratio.get(stat, "")
                rows.append(row)
    return rows


def run():
    with ProcessPoolExecutor(2) as pool:
        rows = [r for group in pool.map(measure, cases()) for r in group]
    save("onset.csv", rows)


def report():
    rows = table(CODE / "onset.csv")
    base = {r["case"]: r for r in table(CODE / "timing.csv")}
    alarm = {(r["case"], r["stat"]): r for r in table(CODE / "alarm.csv")}
    stats = ["p95", "linked_p95", "mean", "linked_mean"]
    for r in rows:
        if r["minimum"] == "20" and r["before"] == r["after"]:
            for name, col in zip(stats, ["base", "linked", "base_avg", "linked_avg"]):
                if r["after"] == "300":
                    assert r[name] == base[r["case"]][col]
                if r["after"] == "90":
                    assert r[name] == alarm[r["case"], name]["rank"]
    for ds in ["RE3-TT", "RE2-TT"]:
        print(
            ds,
            "seconds, target available, median post-target count, median factor mean, top1",
            *stats,
        )
        for min_count in [20, 5]:
            for mode in ["equal", "long"]:
                print("baseline", mode, "minimum count", min_count)
                by = {}
                for r in rows:
                    if (
                        r["dataset"] == ds
                        and int(r["minimum"]) == min_count
                        and r["before"] == (r["after"] if mode == "equal" else "300")
                    ):
                        by.setdefault(int(r["after"]), []).append(r)
                for sec, part in sorted(by.items()):
                    factors = [
                        float(r["factor_mean"]) for r in part if r["factor_mean"]
                    ]
                    print(
                        sec,
                        len(factors),
                        statistics.median(int(r["post_target"]) for r in part),
                        round(statistics.median(factors), 2) if factors else "-",
                        *[sum(r[n] == "1" for r in part) for n in stats],
                    )


if __name__ == "__main__":
    if "--run" in sys.argv:
        run()
    report()
