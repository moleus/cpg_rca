"""How narrow is each relation, and how often does it keep the changed method? Development data only."""

import argparse
from pathlib import Path

import numpy as np

import evaluate
import train

FIELD = {"g_dep_" + k: ("g_dep_" + k, 29.5) for k in ("line", "data", "data_field", "cond", "cond_field", "before", "after", "deep", "log_data",
                                                     "log_data_field", "log_cond", "log_cond_field", "sure", "maybe", "never", "later", "sure2", "maybe2",
                                                     "up_sure", "up_maybe", "up_never", "up_later", "up_sure2", "up_maybe2", "up_path")}
FIELD |= {f"{g}<={d}": (g, d + 0.5) for g in ("g_any", "g_down_stack", "g_up_stack", "g_down_log", "g_up_log", "g_data_out", "g_data_in") for d in (1, 2, 3, 4) if d < 3 or "data" not in g}
FIELD |= {"g_between": ("g_between", 17.5)}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--data", type=Path, required=True)
    p.add_argument("--part", default="dev")
    a = p.parse_args()
    old = train.panel()
    truth = {k: r for k, r in train.labels(a.data, set(train.projects(a.part))).items() if train.eligible(r) and not (a.part == "sealed" and k in old)}
    s = evaluate.strata(truth)
    for name in ("hard, stack", "hard, logs only", "hard d=2", "hard d=3"):
        cases = [truth[k] for k in truth if name in s[k]]
        print(f"\n== {name}: {len(cases)}\n{'relation':20s} keeps   size(median)  share of methods  lift")
        rows = []
        for label, (g, limit) in FIELD.items():
            sizes = np.array([r["info"]["sizes"].get(label, 0) for r in cases], float)
            total = np.array([r["info"]["methods"] for r in cases], float)
            keep = np.array([any(t["graph"][g] < limit for t in r["truth"]) for r in cases])
            some = sizes > 0
            if keep.sum() >= 5:
                share = (sizes / total)[some].mean()
                rows.append((keep.sum() / len(cases) / max(share, 1e-9), label, keep.mean(), np.median(sizes[some]), share, some.mean()))
        for lift, label, k, size, share, some in sorted(rows, reverse=True):
            print(f"{label:20s} {100 * k:5.1f}%  {size:8.0f}   {100 * share:8.3f}%   {lift:7.0f}   present in {100 * some:.0f}%")


if __name__ == "__main__":
    main()
