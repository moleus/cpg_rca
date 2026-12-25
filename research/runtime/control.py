"""Does the gain of the static graph without test names need the exact edges? Permuted graph controls."""

import collections
import csv
import glob
import gzip
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

import rank as R

VARIANTS = {"static_notn": ("F", "GS"), "flat_entry_notn": ("F", "E"), "static_perm_notn": ("F", "GSP"),
            "static_permfile_notn": ("F", "GSPF")}


def within_file(edges, methods, rng):
    groups = collections.defaultdict(list)
    for i, (_, v) in enumerate(edges):
        groups[methods[v]["file"]].append(i)
    out = list(edges)
    for ids in groups.values():
        targets = [edges[i][1] for i in ids]
        rng.shuffle(targets)
        for i, v in zip(ids, targets):
            out[i] = (edges[i][0], int(v))
    return out


def build_one(job):
    path, replicate, out = job
    with gzip.open(path, "rt") as fh:
        rec = json.load(fh)
    if R.exclusion(rec):
        return 0
    info, groups, y, train = R.features(rec)
    n = len(rec["methods"])
    static = [tuple(e) for e in rec["static"]]
    by_name = collections.defaultdict(list)
    for u, sites in rec["sites"].items():
        for line, name in sites:
            by_name[(int(u), name)].append(line)
    lines = [by_name.get((u, rec["methods"][v]["name"]), []) for u, v in static]
    rng = np.random.default_rng(sum(map(ord, rec["project"])) * 1000 + rec["bug"] + 1000003 * replicate)
    permuted = R.permuted(static, rng)
    local = within_file(static, rec["methods"], rng)
    name = f"{rec['project']}-{rec['bug']}"
    np.savez_compressed(Path(out) / f"{name}.npz", y=y, train=train, F=groups["F"], E=groups["E"], GS=groups["GS"],
                        GSP=R.graph_features(n, permuted, lines, rec["frames"], rec["entry"]),
                        GSPF=R.graph_features(n, local, lines, rec["frames"], rec["entry"]))
    info["called"] = bool(info["truth_entry"])
    Path(out, f"{name}.json").write_text(json.dumps(info))
    return 1


def features(records, replicate, out):
    Path(out).mkdir(exist_ok=True)
    found = {}
    for d in records.split(","):
        for p in sorted(glob.glob(f"{d}/**/*.json.gz", recursive=True)):
            found[Path(p).name] = p
    with ProcessPoolExecutor(4) as pool:
        print("bugs", sum(pool.map(build_one, [(found[k], int(replicate), out) for k in sorted(found)])))


def train(feats, variant, replicate, out):
    R.VARIANTS = VARIANTS
    R.SEEDS = (1, 2, 3) if replicate == "1" else (4, 5, 6)
    R.train(feats, variant, out)
    Path(out, f"{variant}.csv").rename(Path(out, f"{variant}.r{replicate}.csv"))


def report(feats, ranks, out):
    from scipy.stats import binomtest
    Path(out).mkdir(exist_ok=True)
    bugs = R.load(feats)
    keys = [(b["project"], b["bug"]) for b in bugs]
    table = {}
    for path in glob.glob(f"{ranks}/**/*.csv", recursive=True):
        with open(path) as fh:
            table[Path(path).stem] = {(p, int(b)): int(r) for p, b, r in csv.reader(fh)}
    strata = {"all": keys, "hard": [k for b, k in zip(bugs, keys) if b["hard"]]}
    summary, pairs = [], []
    for stratum, ks in strata.items():
        for name in sorted(table):
            r = np.array([table[name][k] for k in ks])
            summary.append([stratum, *name.split("."), len(ks), *[int((r <= t).sum()) for t in (1, 5, 10)]])
        for replicate in ("r1", "r2"):
            for other in ("static_perm_notn", "static_permfile_notn", "flat_entry_notn"):
                a = np.array([table[f"static_notn.{replicate}"][k] for k in ks])
                b = np.array([table[f"{other}.{replicate}"][k] for k in ks])
                for t in (1, 5, 10):
                    win, loss = int(((a <= t) & (b > t)).sum()), int(((b <= t) & (a > t)).sum())
                    p = binomtest(win, win + loss).pvalue if win + loss else 1.0
                    pairs.append([stratum, replicate, "static_notn", other, t, win, loss, f"{p:.3g}"])
    for name, header, rows in (("summary.csv", "stratum ranker replicate bugs top1 top5 top10", summary),
                               ("pairs.csv", "stratum replicate a b top only_a only_b mcnemar_p", pairs)):
        with open(Path(out) / name, "w") as fh:
            w = csv.writer(fh, lineterminator="\n")
            w.writerow(header.split())
            w.writerows(rows)
        for row in rows:
            print(",".join(map(str, row)))


if __name__ == "__main__":
    command, *args = sys.argv[1:]
    {"features": features, "train": train, "report": report}[command](*args)
