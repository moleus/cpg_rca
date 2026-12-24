"""Study 2: what the failing run adds to the graph, and whether the graph still adds when the failing run is known."""

import collections
import csv
import glob
import gzip
import json
import math
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

import rank as R

LEARNED = {
    "flat": ("F", "TN"), "static": ("F", "TN", "GS"),
    "flat_E": ("F", "TN", "EX"), "static_E": ("F", "TN", "GS", "EX"),
    "flat_S": ("F", "TN", "EX", "SP"), "static_S": ("F", "TN", "GS", "EX", "SP"),
    "dyn_E": ("F", "TN", "GD", "EX"),
    "flat_Eperm": ("F", "TN", "EXp"), "static_Eperm": ("F", "TN", "GS", "EXp"),
    "flat_Sperm": ("F", "TN", "EXp", "SPp"), "static_Sperm": ("F", "TN", "GS", "EXp", "SPp"),
}
NOTN = ("flat", "static", "flat_E", "static_E", "flat_S", "static_S", "dyn_E")
TRACED = {
    "flat_E1": ("F", "TN", "E1"), "static_E1": ("F", "TN", "GS", "E1"),
    "flat_E1_order": ("F", "TN", "E1", "OR"), "static_E1_order": ("F", "TN", "GS", "E1", "OR"),
    "dyn_E1": ("F", "TN", "GD1", "E1"), "trace_graph": ("F", "TN", "GT", "E1", "OR"),
    "flat_Sctl": ("F", "TN", "EX", "SC"), "static_Sctl": ("F", "TN", "GS", "EX", "SC"),
}
VARIANTS = dict(LEARNED)
VARIANTS.update({k + "_notn": tuple(g for g in LEARNED[k] if g != "TN") for k in NOTN})
VARIANTS.update(TRACED)
WITHIN = ("flat", "static", "flat_E", "static_E", "flat_S", "static_S", "flat_E1", "static_E1")
VARIANTS.update({k + "_within": VARIANTS[k] for k in WITHIN})
FOLDS = 10
FORMULA_BASES = ("flat", "static", "flat_notn", "static_notn")


def log_l_parts(ef, ep, runs, passing):
    """log of the product in theorem 4 for methods executed in every failing run, minus infinity otherwise."""
    ep = np.minimum(ep, passing)
    out = np.zeros(len(ef))
    for j in range(1, runs + 1):
        out += np.log((passing + j) / (ep + j))
    return np.where(ef >= runs, out, -np.inf)


def spectrum(ef, ep, runs, passing):
    nf = runs - ef
    zero = np.zeros(len(ef))
    fail = ef / max(1, runs)
    ok = ep / max(1, passing)
    return {
        "ochiai": np.divide(ef, np.sqrt(runs * (ef + ep)), out=zero.copy(), where=ef + ep > 0),
        "tarantula": np.divide(fail, fail + ok, out=zero.copy(), where=fail + ok > 0),
        "jaccard": ef / np.maximum(1, runs + ep),
        "dstar": np.divide(ef ** 2, ep + nf, out=np.where(ef > 0, 1e9, 0.0), where=ep + nf > 0),
        "op": ef - ep / (passing + 1),
    }


def spectrum_features(ef, ep, runs, passing):
    prod = log_l_parts(ef, ep, runs, passing)
    s = spectrum(ef, ep, runs, passing)
    return np.column_stack([np.log1p(ep), ep / max(1, passing), np.where(np.isfinite(prod), prod, -1), s["ochiai"],
                            np.minimum(s["dstar"], 1e9), s["tarantula"], s["jaccard"]]).astype(np.float32)


def executed_features(ef, runs):
    return np.column_stack([ef > 0, ef / max(1, runs), ef >= runs]).astype(np.float32)


def dense(d, n):
    out = np.zeros(n)
    for k, v in d.items():
        out[int(k)] = v
    return out


def induced(edges, lines, keep):
    picked = [i for i, (u, v) in enumerate(edges) if keep[u] and keep[v]]
    return [edges[i] for i in picked], [lines[i] for i in picked]


def traced_groups(rec, trace, n, static, lines, frames, entry, ef, ep, runs, passing, rng):
    first = trace["runs"][0]
    q = {int(k): v for k, v in first["nodes"].items()}
    e1 = np.zeros(n)
    order = np.zeros((n, 9), np.float32)
    end = max(1, first["end"])
    recency = {m: i for i, m in enumerate(sorted(q, key=lambda m: -q[m][2]))}
    for m, (count, start, last, left, depth) in q.items():
        e1[m] = 1
        order[m] = [math.log1p(count), start / end, math.log1p(max(0, end - last)), math.log1p(max(0, end - max(left, 0))), left < last,
                    depth, recency[m], recency[m] / max(1, len(q)), len(q)]
    order[e1 == 0] = [0, -1, 20, 20, 0, -1, n, 2, len(q)]
    calls = [(u, v) for u, v, _ in first["edges"]]
    by_name = collections.defaultdict(list)
    for u, s in rec["sites"].items():
        for line, name in s:
            by_name[(int(u), name)].append(line)
    call_lines = [by_name.get((u, rec["methods"][v]["name"]), []) for u, v in calls]
    dyn_edges, dyn_lines = induced(static, lines, e1 > 0)
    top = dense(trace["ctl"], n)
    total = trace["ctl_tests"]
    if not total:
        top, total = ep, passing
    groups = {
        "E1": e1[:, None].astype(np.float32), "OR": order,
        "GD1": R.graph_features(n, dyn_edges, dyn_lines, frames, entry),
        "GT": R.graph_features(n, calls, call_lines, frames, entry),
        "SC": np.hstack([spectrum_features(ef, np.minimum(top, total), runs, max(1, int(total))),
                         np.full((n, 1), math.log1p(total), np.float32)]),
    }
    return groups, {"e1": e1, "ep_ctl": np.minimum(top, total), "p_ctl": np.array(total)}


def build_one(job):
    path, trace_path, out = job
    with gzip.open(path, "rt") as fh:
        rec = json.load(fh)
    if R.exclusion(rec):
        return None
    info, groups, y, train = R.features(rec)
    n = len(rec["methods"])
    name = f"{rec['project']}-{rec['bug']}"
    rng = np.random.default_rng(sum(map(ord, rec["project"])) * 1000 + rec["bug"] + 7)
    ef = dense(rec["failing_covered"], n)
    runs = max(1, rec["failing_runs"])
    ep = np.array([rec["counts"].get(str(i), (0, 0))[1] for i in range(n)], float)
    passing = max(1, rec["tests_run"], int(ep.max()))
    static = [tuple(e) for e in rec["static"]]
    by_name = collections.defaultdict(list)
    for u, s in rec["sites"].items():
        for line, callee in s:
            by_name[(int(u), callee)].append(line)
    lines = [by_name.get((u, rec["methods"][v]["name"]), []) for u, v in static]
    frames, entry = rec["frames"], rec["entry"]
    perm = rng.permutation(n)
    dyn_edges, dyn_lines = induced(static, lines, ef > 0)
    data = {"F": groups["F"], "TN": groups["TN"], "GS": groups["GS"],
            "EX": executed_features(ef, runs), "SP": spectrum_features(ef, ep, runs, passing),
            "EXp": executed_features(ef[perm], runs), "SPp": spectrum_features(ef[perm], ep, runs, passing),
            "GD": R.graph_features(n, dyn_edges, dyn_lines, frames, entry),
            "ef": ef.astype(np.float32), "efp": ef[perm].astype(np.float32), "ep": ep.astype(np.float32),
            "y": y, "train": train}
    traced = False
    if trace_path:
        with gzip.open(trace_path, "rt") as fh:
            trace = json.load(fh)
        if trace.get("status") == "ok" and trace["n_methods"] == n and trace["runs"] and trace["runs"][0]["nodes"]:
            more, extra = traced_groups(rec, trace, n, static, lines, frames, entry, ef, ep, runs, passing, rng)
            data.update(more)
            data.update(extra)
            traced = True
    info.update(runs=runs, passing=passing, traced=traced,
                executed=bool((ef[info["truth"]] > 0).any()), executed_all=bool((ef[info["truth"]] >= runs).any()),
                share_executed=float((ef > 0).mean()))
    info["plain"] = {k: R.worst_rank(v, info["truth"]) for k, v in spectrum(ef, ep, runs, passing).items()}
    np.savez_compressed(Path(out) / f"{name}.npz", **data)
    Path(out, f"{name}.json").write_text(json.dumps(info))
    return name, traced


def build(records, traces, out):
    Path(out).mkdir(exist_ok=True)
    found, extra = {}, {}
    for d in records.split(","):
        for p in sorted(glob.glob(f"{d}/**/*.json.gz", recursive=True)):
            found[Path(p).name] = p
    for p in sorted(glob.glob(f"{traces}/**/*.json.gz", recursive=True)):
        extra[Path(p).name] = p
    with ProcessPoolExecutor(4) as pool:
        done = [r for r in pool.map(build_one, [(found[k], extra.get(k), out) for k in sorted(found)]) if r]
    print("bugs", len(done), "traced", sum(t for _, t in done))


def load(feats, traced_only=False):
    bugs = [json.loads(p.read_text()) for p in sorted(Path(feats).glob("*.json"))]
    return [b for b in bugs if b["traced"] or not traced_only]


def positions(score):
    order = np.argsort(-score, kind="stable")
    pos = np.empty(len(score), int)
    pos[order] = np.arange(1, len(score) + 1)
    return pos


def rank_prior(ranks, total):
    """Probability that the true method is at rank i, from the best true ranks of other bugs: smoothed and not rising."""
    edges = [1]
    while edges[-1] <= 1500:
        edges.append(max(edges[-1] + 1, int(edges[-1] * 1.35)))
    ranks = np.array(ranks)
    density = []
    for lo, hi in zip(edges, edges[1:]):
        density.append(((ranks >= lo) & (ranks < hi)).sum() / (hi - lo) / len(ranks))
    density = np.maximum(np.minimum.accumulate(density), 1e-9)
    rest = max((ranks >= edges[-1]).mean(), 1e-4)
    table = np.empty(total + 1)
    table[0] = 0
    for (lo, hi), v in zip(zip(edges, edges[1:]), density):
        table[lo:min(hi, total + 1)] = v
    if total >= edges[-1]:
        table[edges[-1]:] = max(rest / max(1000, total - 1500), 1e-12)
    return table


def formulas(feats, variant, bugs, scores, rows):
    """Formula rankers and hard filters on top of a list without execution data; also predictions J2 and J3."""
    data = []
    for i, b in enumerate(bugs):
        z = np.load(f"{feats}/{b['project']}-{b['bug']}.npz")
        keys = ["ef", "efp", "ep"] + (["e1", "ep_ctl", "p_ctl"] if b["traced"] else [])
        d = {k: z[k] for k in keys}
        d["pos"] = positions(scores[i])
        d["best"] = int(min(d["pos"][t] for t in b["truth"]))
        data.append(d)
    out = collections.defaultdict(list)
    extra = []
    for held in sorted({b["project"] for b in bugs}):
        others = [i for i, b in enumerate(bugs) if b["project"] != held]
        ranks = [data[i]["best"] for i in others]
        c = float(np.mean([bugs[i]["executed_all"] for i in others]))
        c_exec = float(np.mean([bugs[i]["executed"] for i in others]))
        limit = 30000
        seen, total = np.zeros(limit), np.zeros(limit)
        for i in others:
            order = np.argsort(data[i]["pos"])[:limit]
            seen[:len(order)] += data[i]["ef"][order] > 0
            total[:len(order)] += 1
        e_by_rank = np.divide(seen, total, out=np.full(limit, seen.sum() / total.sum()), where=total >= 20)
        for i, b in enumerate(bugs):
            if b["project"] != held:
                continue
            d, truth, n = data[i], b["truth"], b["n"]
            runs, passing = b["runs"], b["passing"]
            prior = np.log2(rank_prior(ranks, n))[d["pos"]]
            def add(name, ef, ep, runs_, passing_, share):
                product = np.exp(log_l_parts(ef, ep, runs_, passing_))
                weight = 1 - share + share * product
                score = prior + np.log2(np.maximum(weight, 1e-12))
                out[name].append([b["project"], b["bug"], R.worst_rank(score, truth)])
                return score
            zero = np.zeros(n)
            for tag, ef in (("", d["ef"]), ("perm", d["efp"])):
                add(f"{variant}+lE{tag}", ef, zero, runs, 0, c)
                add(f"{variant}+lS{tag}", ef, d["ep"], runs, passing, c)
                score = np.where(ef > 0, 2 * n - d["pos"], n - d["pos"])
                out[f"{variant}+filter{tag}"].append([b["project"], b["bug"], R.worst_rank(score, truth)])
            row = {"project": b["project"], "bug": b["bug"], "variant": variant, "c": c,
                   "top100_share": float((d["ef"][np.argsort(d["pos"])[:100]] > 0).mean()), "share": b["share_executed"]}
            r = d["best"]
            p = np.zeros(10)
            p[0] = 1
            for e in e_by_rank[:min(r - 1, limit)]:
                p[1:] = p[1:] * (1 - e) + p[:-1] * e
                p[0] *= 1 - e
                if p.sum() < 1e-12:
                    break
            row["predicted_top10"] = c_exec * float(p.sum())
            actual = [x for x in out[f"{variant}+filter"] if x[0] == b["project"] and x[1] == b["bug"]][-1][2]
            row["actual_top10"] = int(actual <= 10)
            if b["traced"]:
                total_ctl = max(1, int(d["p_ctl"]))
                ctl_ef = d["ef"]
                reweighted = add(f"{variant}+lSctl", ctl_ef, d["ep_ctl"], runs, total_ctl, c)
                add(f"{variant}+lE1", d["e1"], zero, 1, 0, c)
                executed = d["ef"] > 0
                before = [int((executed & (prior >= prior[t])).sum()) for t in truth if executed[t]]
                after = [int((executed & (reweighted >= reweighted[t])).sum()) for t in truth if executed[t]]
                every = [t for t in truth if executed[t] and d["ep_ctl"][t] >= total_ctl]
                row.update(all_ctl_truth=bool(every),
                           all_ctl_gain=bool(every and min(after) < min(before)) if every else False,
                           truth_ctl_share=float(min(d["ep_ctl"][t] for t in truth if executed[t]) / total_ctl) if before else None,
                           has_frames=bool(b["frames"]))
            extra.append(row)
    rows.update(out)
    Path(f"ranks/{variant}.json").write_text(json.dumps(extra))


def train(feats, variant, out):
    import lightgbm as lgb
    Path(out).mkdir(exist_ok=True)
    within = variant.endswith("_within")
    bugs = load(feats, variant.removesuffix("_within") in TRACED)
    data = []
    for b in bugs:
        z = np.load(f"{feats}/{b['project']}-{b['bug']}.npz")
        data.append((np.hstack([z[g] for g in VARIANTS[variant]]), z["y"], z["train"]))
    scores = [None] * len(bugs)
    if within:
        order = collections.defaultdict(list)
        for i, b in enumerate(bugs):
            order[b["project"]].append(i)
        folds = []
        for project, ids in sorted(order.items()):
            shuffled = np.random.default_rng(len(ids)).permutation(ids)
            for k in range(min(FOLDS, len(ids))):
                test = [int(i) for i in shuffled[k::FOLDS]]
                folds.append((f"{project}/{k}", [i for i in ids if i not in test], test))
    else:
        folds = [(held, [i for i, b in enumerate(bugs) if b["project"] != held],
                  [i for i, b in enumerate(bugs) if b["project"] == held]) for held in sorted({b["project"] for b in bugs})]
    for held, fit, test in folds:
        X = np.vstack([data[i][0][data[i][2]] for i in fit])
        y = np.concatenate([data[i][1][data[i][2]] for i in fit])
        group = [int(data[i][2].sum()) for i in fit]
        for seed in R.SEEDS:
            model = lgb.train(dict(R.PARAMS, seed=seed), lgb.Dataset(X, y, group=group), R.ROUNDS)
            for i in test:
                s = model.predict(data[i][0], raw_score=True)
                scores[i] = s if scores[i] is None else scores[i] + s
        print(variant, held, len(test), flush=True)
    rows = {variant: [[b["project"], b["bug"], R.worst_rank(scores[i], b["truth"])] for i, b in enumerate(bugs)]}
    if variant in FORMULA_BASES:
        formulas(feats, variant, bugs, scores, rows)
    for name, table in rows.items():
        with open(Path(out) / f"{name}.csv", "w") as fh:
            csv.writer(fh).writerows(table)


MAIN = [("static_E", "flat_E"), ("static_S", "flat_S"), ("static_E", "static"), ("flat_E", "flat")]
OTHER = [("static", "flat"), ("static_S", "static"), ("flat_S", "flat"), ("static_S", "static_E"), ("flat_S", "flat_E"),
         ("dyn_E", "flat_E"), ("dyn_E", "static_E"), ("static_E", "static_Eperm"), ("flat_E", "flat_Eperm"),
         ("static_S", "static_Sperm"), ("static+lE", "flat+lE"), ("static+lS", "flat+lS"), ("static+filter", "flat+filter"),
         ("flat_E", "flat+lE"), ("flat_S", "flat+lS"), ("static+lS", "static"), ("flat+lS", "flat"),
         ("static_E_notn", "flat_E_notn"), ("static_S_notn", "flat_S_notn"), ("static_E_notn", "static_notn"),
         ("flat_E_notn", "flat_notn"), ("static_E1", "flat_E1"), ("static_E1_order", "static_E1"),
         ("flat_E1_order", "flat_E1"), ("static_E1", "static"), ("trace_graph", "flat_E1_order"), ("dyn_E1", "flat_E1"),
         ("static_Sctl", "flat_Sctl"), ("static_Sctl", "static_S"), ("static+lSctl", "flat+lSctl")]
PLAIN = ("ochiai", "tarantula", "jaccard", "dstar", "op")


OLD = {"Chart": 26, "Closure": 133, "Lang": 65, "Math": 106, "Mockito": 38, "Time": 27}


def report(feats, ranks, out):
    from scipy.stats import binomtest
    Path(out).mkdir(exist_ok=True)
    bugs = load(feats)
    keys = [(b["project"], b["bug"]) for b in bugs]
    table = {k: {keys[i]: b["plain"][k] for i, b in enumerate(bugs)} for k in PLAIN}
    for path in glob.glob(f"{ranks}/**/*.csv", recursive=True):
        with open(path) as fh:
            table[Path(path).stem] = {(p, int(b)): int(r) for p, b, r in csv.reader(fh)}
    info = {k: b for k, b in zip(keys, bugs)}
    old = {(p, i) for p, last in OLD.items() for i in range(1, last + 1)}
    strata = {"all": keys, "hard": [k for k in keys if info[k]["hard"]],
              "one_test": [k for k in keys if info[k]["runs"] == 1],
              "one_test_hard": [k for k in keys if info[k]["runs"] == 1 and info[k]["hard"]],
              "old395": [k for k in keys if k in old]}
    summary = []
    for stratum, ks in strata.items():
        for name in sorted(table):
            have = [k for k in ks if k in table[name]]
            if not have:
                continue
            r = np.array([table[name][k] for k in have], float)
            summary.append([stratum, name, len(have), *[int((r <= t).sum()) for t in (1, 3, 5, 10)],
                            *[round(float((r <= t).mean()), 4) for t in (1, 3, 5, 10)], round(float((1 / r).mean()), 4)])
    with open(Path(out) / "summary.csv", "w") as fh:
        w = csv.writer(fh)
        w.writerow("stratum ranker bugs top1 top3 top5 top10 top1_rate top3_rate top5_rate top10_rate mrr".split())
        w.writerows(summary)
    counted = dict(table)
    first = Path(__file__).parent / "results" / "ranks.csv"
    with open(first) as fh:
        for row in csv.DictReader(fh):
            for name, value in row.items():
                if name not in ("project", "bug", "candidates", "hard", "frames", "truth_in_entry_calls", "truth_executed_in_normal_runs"):
                    counted.setdefault("study1:" + name, {})[(row["project"], int(row["bug"]))] = int(value)
    with open(Path(out) / "old395.csv", "w") as fh:
        w = csv.writer(fh)
        w.writerow(["ranker", "usable_of_395", "top1", "top3", "top5", "top10"])
        for name, ranks_of in sorted(counted.items()):
            have = [ranks_of[k] for k in old if k in ranks_of]
            w.writerow([name, len(have)] + [sum(r <= t for r in have) for t in (1, 3, 5, 10)])
    rng = np.random.default_rng(0)
    pairs = []
    for kind, listed in (("main", MAIN), ("other", OTHER)):
        for a, b in listed:
            if a not in table or b not in table:
                continue
            for stratum, ks in strata.items():
                have = [k for k in ks if k in table[a] and k in table[b]]
                if not have:
                    continue
                ra, rb = np.array([table[a][k] for k in have]), np.array([table[b][k] for k in have])
                projects = sorted({k[0] for k in have})
                size = np.array([sum(k[0] == q for k in have) for q in projects])
                draws = rng.integers(0, len(projects), (10000, len(projects)))
                for top in (1, 3, 5, 10):
                    ha, hb = ra <= top, rb <= top
                    only_a, only_b = int((ha & ~hb).sum()), int((hb & ~ha).sum())
                    p = binomtest(only_a, only_a + only_b).pvalue if only_a + only_b else 1.0
                    diff = np.array([sum(int(ha[i]) - int(hb[i]) for i, k in enumerate(have) if k[0] == q) for q in projects])
                    lo, hi = np.quantile(diff[draws].sum(1) / size[draws].sum(1), [0.025, 0.975])
                    pairs.append([kind, a, b, stratum, top, len(have), only_a, only_b, f"{p:.3g}",
                                  round(float(ha.mean() - hb.mean()), 4), round(float(lo), 4), round(float(hi), 4),
                                  round(float((1 / ra - 1 / rb).mean()), 4)])
    with open(Path(out) / "pairs.csv", "w") as fh:
        w = csv.writer(fh)
        w.writerow("kind a b stratum top bugs only_a only_b mcnemar_p diff diff_lo diff_hi mrr_diff".split())
        w.writerows(pairs)
    checks = {"J1_true_method_executed": [sum(b["executed"] for b in bugs), len(bugs)],
              "J1_one_test": [sum(b["executed"] for b in bugs if b["runs"] == 1), sum(b["runs"] == 1 for b in bugs)]}
    cut = []
    for b in bugs:
        if b["traced"]:
            z = np.load(f"{feats}/{b['project']}-{b['bug']}.npz")
            cut.append(bool(z["e1"][b["truth"]].any()))
    checks["J1_before_failure_first_test"] = [sum(cut), len(cut)]
    for path in glob.glob(f"{ranks}/**/*.json", recursive=True):
        rows = json.loads(Path(path).read_text())
        v = rows[0]["variant"]
        mean = lambda f: float(np.mean([f(r) for r in rows]))
        checks[f"J2_{v}"] = {"top100_executed": mean(lambda r: r["top100_share"]), "project_executed": mean(lambda r: r["share"])}
        checks[f"J3_{v}"] = {"predicted_top10": mean(lambda r: r["predicted_top10"]), "actual_top10": mean(lambda r: r["actual_top10"]), "bugs": len(rows)}
        traced = [r for r in rows if "all_ctl_truth" in r]
        if traced:
            wins = [k for k in keys if k in table.get("static+lSctl", {}) and table["static+lSctl"][k] <= 10 < table["flat+lSctl"][k]]
            shares = {(r["project"], r["bug"]): r["truth_ctl_share"] for r in traced}
            framed = {(r["project"], r["bug"]) for r in traced if r["has_frames"]}
            for label, group in (("all", traced), ("with_frames", [r for r in traced if r["has_frames"]])):
                won = [k for k in wins if (label == "all" or k in framed) and shares.get(k) is not None]
                checks[f"J5_{v}_{label}"] = {
                    "true_in_every_control_test": sum(r["all_ctl_truth"] for r in group),
                    "of_them_gained_a_place": sum(r["all_ctl_gain"] for r in group), "bugs": len(group),
                    "graph_wins": len(won), "graph_wins_with_share_at_least_half": sum(shares[k] >= 0.5 for k in won)}
    one = strata["one_test"]
    checks["J4_one_test"] = {f"top{t}": {m: int(sum(table[m][k] <= t for k in one)) for m in PLAIN} for t in (1, 3, 5, 10)}
    executed_truth = [k for k in one if info[k]["executed"]]
    checks["J4_differences_when_true_executed"] = sum(len({table[m][k] for m in PLAIN}) > 1 for k in executed_truth)
    checks["J4_bugs_true_executed"] = len(executed_truth)
    (Path(out) / "checks.json").write_text(json.dumps(checks, indent=1))
    with open(Path(out) / "ranks.csv", "w") as fh:
        w = csv.writer(fh)
        names = sorted(table)
        w.writerow(["project", "bug", "candidates", "hard", "failing_tests", "executed"] + names)
        for k in keys:
            w.writerow([*k, info[k]["n"], int(info[k]["hard"]), info[k]["runs"], int(info[k]["executed"])] + [table[x].get(k, "") for x in names])
    print(json.dumps(checks))
    for row in summary:
        if row[0] in ("all", "hard"):
            print(",".join(map(str, row)))
    for row in pairs:
        if row[0] == "main" and row[4] == 10:
            print(",".join(map(str, row)))


if __name__ == "__main__":
    command, *args = sys.argv[1:]
    {"features": build, "train": train, "report": report}[command](*args)
