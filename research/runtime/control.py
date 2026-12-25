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
            "static_permfile_notn": ("F", "GSPF"),
            "flat_entry_near_notn": ("F", "E", "N"), "static_near_notn": ("F", "E", "N", "GS"),
            "static_near_perm_notn": ("F", "E", "N", "GSP"), "static_near_permfile_notn": ("F", "E", "N", "GSPF")}
# The same with the methods executed by the first triggering test before its failure.
VARIANTS.update({k.replace("_notn", "_E1_notn"): v + ("E1",) for k, v in list(VARIANTS.items()) if "near" in k})
NEAR = ("static_near_notn", "flat_entry_near_notn", "static_near_perm_notn", "static_near_permfile_notn")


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


def near_features(methods, entry):
    """What the flat ranker knows about the neighbourhood of the entry calls, without any edge beyond them."""
    n = len(methods)
    cls = collections.Counter((methods[e]["pkg"], methods[e]["cls"]) for e in entry)
    file = collections.Counter(methods[e]["file"] for e in entry)
    pkg = collections.Counter(methods[e]["pkg"] for e in entry)
    query = sorted({w for e in entry for w in R.words(methods[e]["cls"].replace("$", " ") + " " + methods[e]["name"])})
    body = R.bm25([m["words"] for m in methods], query)
    name = R.bm25([collections.Counter(R.words(m["cls"].replace("$", " ") + " " + m["name"])) for m in methods], query)
    parts = [p.split(".") for p in pkg]
    depth = {}
    for m in methods:
        if m["pkg"] not in depth:
            best, own = 0, m["pkg"].split(".")
            for other in parts:
                common = 0
                for a, b in zip(own, other):
                    if a != b:
                        break
                    common += 1
                best = max(best, common)
            depth[m["pkg"]] = best
    rows = [[cls[(m["pkg"], m["cls"])] > 0, file[m["file"]] > 0, pkg[m["pkg"]] > 0, cls[(m["pkg"], m["cls"])],
             file[m["file"]], pkg[m["pkg"]], depth[m["pkg"]], len(entry), body[i], name[i], 0] for i, m in enumerate(methods)]
    out = np.array(rows, np.float32)
    out[:, 10] = np.argsort(np.argsort(body)) / max(1, n - 1)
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
    executed = np.zeros((n, 1), np.float32)
    trace_path = Path("traces").rglob(f"{name}.json.gz")
    for p in trace_path:
        with gzip.open(p, "rt") as fh:
            trace = json.load(fh)
        if trace.get("status") == "ok" and trace["n_methods"] == n and trace["runs"][0]["nodes"]:
            executed[[int(k) for k in trace["runs"][0]["nodes"]]] = 1
    if not executed.any():
        return 0
    np.savez_compressed(Path(out) / f"{name}.npz", E1=executed, y=y, train=train, F=groups["F"], E=groups["E"], GS=groups["GS"],
                        N=near_features(rec["methods"], rec["entry"]),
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
            have = [k for k in ks if k in table[name]]
            r = np.array([table[name][k] for k in have])
            summary.append([stratum, *name.split("."), len(have), *[int((r <= t).sum()) for t in (1, 3, 5, 10)]])
        for replicate in ("r1", "r2"):
            compared = [("static_notn", x) for x in ("static_perm_notn", "static_permfile_notn", "flat_entry_notn")]
            compared += [("static_near_notn", x) for x in ("flat_entry_near_notn", "static_near_perm_notn",
                                                           "static_near_permfile_notn")]
            compared += [("flat_entry_near_notn", "flat_entry_notn"), ("static_near_notn", "static_notn")]
            compared += [("static_near_E1_notn", x) for x in ("flat_entry_near_E1_notn", "static_near_perm_E1_notn",
                                                              "static_near_permfile_E1_notn")]
            compared = [c for c in compared if f"{c[0]}.{replicate}" in table and f"{c[1]}.{replicate}" in table]
            for first, other in compared:
                have = [k for k in ks if k in table[f"{first}.{replicate}"] and k in table[f"{other}.{replicate}"]]
                a = np.array([table[f"{first}.{replicate}"][k] for k in have])
                b = np.array([table[f"{other}.{replicate}"][k] for k in have])
                for t in (1, 5, 10):
                    win, loss = int(((a <= t) & (b > t)).sum()), int(((b <= t) & (a > t)).sum())
                    p = binomtest(win, win + loss).pvalue if win + loss else 1.0
                    pairs.append([stratum, replicate, first, other, t, win, loss, f"{p:.3g}"])
    for name, header, rows in (("summary.csv", "stratum ranker replicate bugs top1 top3 top5 top10", summary),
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
