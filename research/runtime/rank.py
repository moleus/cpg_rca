"""Features, leave-one-project-out rankers and paired statistics over the collected records."""

import collections
import csv
import glob
import gzip
import json
import math
import re
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import scipy.sparse as sp

import javafacts as jf

FAR = 99
SEEDS = (1, 2, 3)
PARAMS = {"objective": "lambdarank", "num_leaves": 31, "learning_rate": 0.05, "min_data_in_leaf": 50,
          "feature_fraction": 0.8, "bagging_fraction": 0.8, "bagging_freq": 1, "lambda_l2": 1.0, "verbosity": -1,
          "num_threads": 4, "deterministic": True, "force_row_wise": True}
ROUNDS = 300
NEGATIVES = 400
FLAT = ("F", "TN")
VARIANTS = {
    "flat": FLAT, "flat_entry": FLAT + ("E",), "static": FLAT + ("GS",), "executed": FLAT + ("R",), "runtime": FLAT + ("R", "GR", "ER"),
    "both": FLAT + ("R", "GS", "GR", "ER"), "static_perm": FLAT + ("GSP",), "runtime_perm": FLAT + ("R", "GRP", "ERP"),
}
VARIANTS.update({k + "_notn": tuple(g for g in v if g != "TN") for k, v in list(VARIANTS.items()) if not k.endswith("perm")})


def bm25(bags, query):
    n = len(bags)
    lengths = np.array([sum(b.values()) for b in bags], float)
    avg = lengths.mean() or 1.0
    score = np.zeros(n)
    for w in set(query):
        tf = np.array([b.get(w, 0) for b in bags], float)
        df = (tf > 0).sum()
        if df:
            idf = math.log(1 + (n - df + 0.5) / (df + 0.5))
            score += idf * tf * 2.2 / (tf + 1.2 * (0.25 + 0.75 * lengths / avg))
    return score


def words(text):
    return [w for w in jf.words(text) if len(w) > 1 and w not in jf.STOP]


def bfs(adj, sources, n):
    d = np.full(n, FAR, float)
    queue = collections.deque()
    for s in sources:
        d[s] = 0
        queue.append(s)
    while queue:
        u = queue.popleft()
        if d[u] >= 12:
            continue
        for v in adj.get(u, ()):
            if d[v] > d[u] + 1:
                d[v] = d[u] + 1
                queue.append(v)
    return d


def rwr(matrix, seeds, n, alpha=0.25):
    if not seeds:
        return np.zeros(n)
    r = np.zeros(n)
    for s, w in seeds.items():
        r[s] = w
    r /= r.sum()
    out = np.asarray(matrix.sum(1)).ravel()
    inv = np.divide(1.0, out, out=np.zeros(n), where=out > 0)
    step = (sp.diags(inv) @ matrix).T.tocsr()
    p = r.copy()
    for _ in range(25):
        q = step @ p
        p = (1 - alpha) * (q + r * p[out == 0].sum()) + alpha * r
    return p


def matrix(edges, weights, n):
    if not edges:
        return sp.csr_matrix((n, n))
    u, v = zip(*edges)
    return sp.csr_matrix((weights, (u, v)), (n, n))


def graph_features(n, edges, lines, frames, entry):
    """Features that need only the edge list; `lines` holds the call-site lines of every edge."""
    fwd, bwd, und = collections.defaultdict(set), collections.defaultdict(set), collections.defaultdict(set)
    for u, v in edges:
        fwd[u].add(v)
        bwd[v].add(u)
        und[u].add(v)
        und[v].add(u)
    pos = {}
    for m, p, _ in frames:
        pos[m] = min(p, pos.get(m, FAR))
    top = [m for m, p in pos.items() if p == min(pos.values())] if pos else []
    cols = [bfs(fwd, pos, n), bfs(fwd, top, n), bfs(bwd, pos, n), bfs(und, pos, n), bfs(fwd, entry, n),
            bfs(und, entry, n), bfs(und, set(pos) | set(entry), n)]
    caller, before, after, sibling = np.full(n, FAR), np.full(n, FAR), np.full(n, FAR), np.zeros(n)
    frame_line = collections.defaultdict(list)
    for m, p, line in frames:
        frame_line[m].append((p, line))
    for (u, v), ls in zip(edges, lines):
        for p, line in frame_line.get(u, ()):
            caller[v] = min(caller[v], p)
            if line and any(x < line for x in ls):
                before[v] = min(before[v], p)
            if line and any(x >= line for x in ls):
                after[v] = min(after[v], p)
    for m in pos:
        for u in bwd.get(m, ()):
            for v in fwd.get(u, ()):
                sibling[v] = 1
    direct = np.zeros(n)
    for e in entry:
        direct[e] = 1
    directed = matrix(edges, np.ones(len(edges)), n)
    both = directed + directed.T
    seeds = {m: 1.0 / (1 + p) for m, p in pos.items()}
    walks = [rwr(directed, seeds, n), rwr(both, seeds, n), rwr(both, {e: 1.0 for e in entry}, n)]
    order = np.argsort(np.argsort(walks[1])) / max(1, n - 1)
    indeg = np.log1p([len(bwd.get(i, ())) for i in range(n)])
    outdeg = np.log1p([len(fwd.get(i, ())) for i in range(n)])
    return np.column_stack(cols + [caller, before, after, sibling, direct] + walks + [order, indeg, outdeg]).astype(np.float32)


def weight_features(n, edges, counts, frames, entry):
    out_total, in_total = collections.Counter(), collections.Counter()
    for (u, v), c in zip(edges, counts):
        out_total[u] += c
        in_total[v] += c
    share = [c / out_total[u] for (u, v), c in zip(edges, counts)]
    directed = matrix(edges, np.array(share), n)
    weighted = matrix(edges, np.log1p(np.array(counts, float)), n)
    pos = {}
    for m, p, _ in frames:
        pos[m] = min(p, pos.get(m, FAR))
    seeds = {m: 1.0 / (1 + p) for m, p in pos.items()}
    walks = [rwr(directed, seeds, n), rwr(weighted + weighted.T, seeds, n), rwr(directed, {e: 1.0 for e in entry}, n)]
    from_frames, into, fewest = np.zeros(n), np.zeros(n), np.full(n, -1.0)
    sources = set(pos) | set(entry)
    adj = collections.defaultdict(list)
    for (u, v), c, s in zip(edges, counts, share):
        adj[u].append((v, s))
        if u in sources:
            from_frames[v] = max(from_frames[v], s)
            into[v] = max(into[v], c / in_total[v])
            fewest[v] = math.log1p(c) if fewest[v] < 0 else min(fewest[v], math.log1p(c))
    best = np.zeros(n)
    for s in sources:
        best[s] = 1
    frontier = set(sources)
    for _ in range(5):
        following = set()
        for u in frontier:
            for v, s in adj.get(u, ()):
                if best[u] * s > best[v] + 1e-12:
                    best[v] = best[u] * s
                    following.add(v)
        frontier = following
    return np.column_stack(walks + [from_frames, into, fewest, best]).astype(np.float32)


def permuted(edges, rng):
    targets = [v for _, v in edges]
    rng.shuffle(targets)
    return [(u, int(v)) for (u, _), v in zip(edges, targets)]


def features(rec):
    methods, n = rec["methods"], len(rec["methods"])
    frames = rec["frames"]
    entry = rec["entry"]
    seed = sum(map(ord, rec["project"])) * 1000 + rec["bug"]
    rng = np.random.default_rng(seed)
    messages = " ".join(rec["messages"])
    exceptions = set()
    for m in rec["messages"]:
        found = re.match(r"([\w.$]+)(:|$)", m)
        if found:
            exceptions.add(found.group(1).split(".")[-1].split("$")[-1])
    test_names = [t.split("::") for t in rec["triggers"]]
    bags = [m["words"] for m in methods]
    names = [collections.Counter(words(m["cls"].replace("$", " ") + " " + m["name"])) for m in methods]
    q_msg = words(messages)
    q_tn = words(" ".join(c.split(".")[-1] + " " + t for c, t in test_names))
    q_tn = [w for w in q_tn if w not in ("test", "tests")]
    msg, msg_name, tn, tn_name = bm25(bags, q_msg), bm25(names, q_msg), bm25(bags, q_tn), bm25(names, q_tn)
    pct = lambda s: np.argsort(np.argsort(s)) / max(1, n - 1)

    pos = {}
    for m, p, _ in frames:
        pos[m] = min(p, pos.get(m, FAR))
    by_cls, by_file, by_pkg = {}, {}, {}
    for m, p in pos.items():
        key = (methods[m]["pkg"], methods[m]["cls"].split("$")[0])
        by_cls[(methods[m]["pkg"], methods[m]["cls"])] = min(p, by_cls.get((methods[m]["pkg"], methods[m]["cls"]), FAR))
        by_file[key] = min(p, by_file.get(key, FAR))
        by_pkg[methods[m]["pkg"]] = min(p, by_pkg.get(methods[m]["pkg"], FAR))
    top = methods[min(pos, key=pos.get)]["pkg"].split(".") if pos else []
    per_class = collections.Counter((m["pkg"], m["cls"]) for m in methods)
    test_cls = {re.sub(r"(TestCase|Tests|Test)$", "", c.split(".")[-1]).split("Test")[0] or c for c, _ in test_names}
    test_cls |= {re.sub(r"^Test|Test.*$|_.*$", "", c.split(".")[-1]) for c, _ in test_names}
    test_pkg = {c.rsplit(".", 1)[0] for c, _ in test_names if "." in c}

    F, TN = [], []
    for i, m in enumerate(methods):
        common = 0
        for a, b in zip(m["pkg"].split("."), top):
            if a != b:
                break
            common += 1
        literal = 0
        for lit in m["lits"]:
            for part in re.split(r"%[-\d.]*\w|\{\d*\}", lit):
                if len(part.strip()) >= 6 and part.strip() in messages:
                    literal = max(literal, len(part.strip()))
        p = pos.get(i, FAR)
        F.append([p < FAR, p, 1 / (1 + p) if p < FAR else 0, by_cls.get((m["pkg"], m["cls"]), FAR),
                  by_file.get((m["pkg"], m["cls"].split("$")[0]), FAR), by_pkg.get(m["pkg"], FAR), common, len(frames),
                  msg[i], msg_name[i], 0, literal, bool(exceptions & set(m["throws"])), m["end"] - m["start"] + 1,
                  m["nparams"], m["name"] == "<init>", bool(m["flags"] & jf.F_STATIC), bool(m["flags"] & jf.F_PUBLIC),
                  m["ncalls"], per_class[(m["pkg"], m["cls"])]])
        simple = m["cls"].split("$")[0]
        TN.append([tn[i], tn_name[i], 0, simple in test_cls, m["pkg"] in test_pkg,
                   len(m["name"]) > 3 and any(m["name"].lower() in t.lower() for _, t in test_names)])
    F, TN = np.array(F, np.float32), np.array(TN, np.float32)
    F[:, 10], TN[:, 2] = pct(msg), pct(tn)

    sites = {int(u): v for u, v in rec["sites"].items()}
    by_name = {u: collections.defaultdict(list) for u in sites}
    for u, s in sites.items():
        for line, name in s:
            by_name[u][name].append(line)
    lines_of = lambda es: [by_name.get(u, {}).get(methods[v]["name"], []) for u, v in es]
    static = [tuple(e) for e in rec["static"]]
    runtime = [(u, v) for u, v, _ in rec["runtime"]]
    counts = [c for _, _, c in rec["runtime"]]
    static_lines, runtime_lines = lines_of(static), lines_of(runtime)
    static_perm, runtime_perm = permuted(static, rng), permuted(runtime, rng)

    R = np.zeros((n, 6), np.float32)
    node = {int(k): v for k, v in rec["counts"].items()}
    exits = {int(k): v for k, v in rec["exits"].items()}
    for i in range(n):
        c, t = node.get(i, (0, 0))
        e = exits.get(i, {})
        R[i] = [c > 0, math.log1p(c), math.log1p(t), t / max(1, rec["tests_run"]), math.log1p(sum(e.values())),
                bool(exceptions & set(e))]

    called = np.zeros((n, 1), np.float32)
    called[entry] = 1
    groups = {
        "F": F, "TN": TN, "E": called, "R": R,
        "GS": graph_features(n, static, static_lines, frames, entry),
        "GR": graph_features(n, runtime, runtime_lines, frames, entry),
        "ER": weight_features(n, runtime, counts, frames, entry),
        "GSP": graph_features(n, static_perm, static_lines, frames, entry),
        "GRP": graph_features(n, runtime_perm, runtime_lines, frames, entry),
        "ERP": weight_features(n, runtime_perm, counts, frames, entry),
    }
    y = np.zeros(n, np.int8)
    y[rec["truth"]] = 1
    keep = set(rec["truth"]) | set(pos) | set(entry)
    others = [i for i in range(n) if i not in keep]
    keep |= set(rng.choice(others, min(NEGATIVES, len(others)), replace=False).tolist()) if others else set()
    train = np.zeros(n, bool)
    train[sorted(keep)] = True

    order = np.array([1000.0 - pos[i] if i in pos else 0.0 for i in range(n)])
    ef = np.zeros(n)
    for k, v in rec["failing_covered"].items():
        ef[int(k)] = v
    ep = np.array([node.get(i, (0, 0))[1] for i in range(n)], float)
    nf = max(1, rec["failing_runs"])
    simple = {
        "stack": order,
        "stack_text": np.where(order > 0, order, bm25(bags, q_msg + q_tn) / 1e3),
        "stack_text_notn": np.where(order > 0, order, msg / 1e3),
        "ochiai_reference": np.divide(ef, np.sqrt(nf * (ef + ep)), out=np.zeros(n), where=(ef + ep) > 0),
    }
    true = rec["truth"]
    info = {"project": rec["project"], "bug": rec["bug"], "n": n, "truth": true,
            "hard": not any(t in pos for t in true), "frames": len(frames), "entry": len(entry),
            "truth_entry": any(t in entry for t in true), "truth_executed": any(node.get(t, (0, 0))[0] for t in true),
            "static_edges": len(static), "runtime_edges": len(runtime),
            "simple": {k: worst_rank(v, true) for k, v in simple.items()},
            "names": [f"{methods[t]['cls']}.{methods[t]['name']}" for t in true]}
    return info, groups, y, train


def worst_rank(score, truth):
    best = max(score[t] for t in truth)
    return int((score >= best).sum())


def exclusion(rec):
    if rec["status"] != "ok":
        return rec["status"] + (": " + rec["error"].strip().split("\n")[-1][:80] if rec.get("error") else "")
    # A skipped test with an expected exception is reported as failing, so only the skip hits show what ran.
    if {t.split("::")[1] for t in rec["triggers"]} - {k.rsplit(".", 1)[1] for k in rec["skip_hits"]}:
        return "triggering test not provably excluded"
    if rec["patch_mismatch"]:
        return "patch lines do not match the buggy source"
    if not rec["truth"]:
        return "fix touches no existing method"
    return ""


def one(job):
    path, out = job
    with gzip.open(path, "rt") as fh:
        rec = json.load(fh)
    why = exclusion(rec)
    row = {"project": rec["project"], "bug": rec["bug"], "excluded": why}
    for k in ("tests_run", "profile_seconds", "n_profile_failing", "truncated", "jvms", "total_frames", "mapped_frames",
              "unmapped_runtime", "runtime_methods", "mapped_methods", "patch_mismatch"):
        row[k] = rec.get(k)
    row["methods"] = len(rec.get("methods", []))
    if not why:
        info, groups, y, train = features(rec)
        np.savez_compressed(Path(out) / f"{rec['project']}-{rec['bug']}.npz", y=y, train=train, **groups)
        Path(out, f"{rec['project']}-{rec['bug']}.json").write_text(json.dumps(info))
    return row


def build(records, out):
    """`records` is a comma separated list of directories; a later record of the same bug replaces an earlier one."""
    Path(out).mkdir(exist_ok=True)
    found = {}
    for d in records.split(","):
        for p in sorted(glob.glob(f"{d}/**/*.json.gz", recursive=True)):
            found[Path(p).name] = p
    with ProcessPoolExecutor(4) as pool:
        rows = list(pool.map(one, [(found[k], out) for k in sorted(found)]))
    with open(Path(out) / "bugs.csv", "w") as fh:
        w = csv.DictWriter(fh, list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(collections.Counter(r["excluded"] for r in rows))


def load(out):
    return [json.loads(p.read_text()) for p in sorted(Path(out).glob("*.json"))]


def train(feats, variant, out):
    import lightgbm as lgb
    Path(out).mkdir(exist_ok=True)
    bugs = load(feats)
    data = []
    for b in bugs:
        z = np.load(f"{feats}/{b['project']}-{b['bug']}.npz")
        data.append((np.hstack([z[g] for g in VARIANTS[variant]]), z["y"], z["train"]))
    rows = []
    for held in sorted({b["project"] for b in bugs}):
        fit = [i for i, b in enumerate(bugs) if b["project"] != held]
        test = [i for i, b in enumerate(bugs) if b["project"] == held]
        X = np.vstack([data[i][0][data[i][2]] for i in fit])
        y = np.concatenate([data[i][1][data[i][2]] for i in fit])
        group = [int(data[i][2].sum()) for i in fit]
        scores = {i: 0 for i in test}
        for seed in SEEDS:
            model = lgb.train(dict(PARAMS, seed=seed), lgb.Dataset(X, y, group=group), ROUNDS)
            for i in test:
                scores[i] = scores[i] + model.predict(data[i][0], raw_score=True)
        for i in test:
            b = bugs[i]
            rows.append([b["project"], b["bug"], worst_rank(scores[i], b["truth"])])
        print(variant, held, len(test), flush=True)
    with open(Path(out) / f"{variant}.csv", "w") as fh:
        csv.writer(fh).writerows(rows)


PAIRS = [("runtime", "static"), ("runtime", "flat"), ("both", "static"), ("runtime", "executed")]
SECONDARY = [("static", "flat_entry"), ("runtime", "flat_entry"), ("runtime_notn", "flat_entry_notn"), ("static", "flat"), ("executed", "flat"), ("both", "runtime"), ("static", "static_perm"),
             ("runtime", "runtime_perm"), ("runtime_notn", "static_notn"), ("runtime_notn", "flat_notn"),
             ("both_notn", "static_notn"), ("runtime_notn", "executed_notn")]


def report(feats, ranks, out):
    from scipy.stats import binomtest
    Path(out).mkdir(exist_ok=True)
    bugs = load(feats)
    keys = [(b["project"], b["bug"]) for b in bugs]
    table = {k: {keys[i]: bugs[i]["simple"][k] for i in range(len(bugs))} for k in bugs[0]["simple"]}
    for path in glob.glob(f"{ranks}/**/*.csv", recursive=True):
        with open(path) as fh:
            table[Path(path).stem] = {(p, int(b)): int(r) for p, b, r in csv.reader(fh)}
    names = sorted(table)
    with open(Path(out) / "ranks.csv", "w") as fh:
        w = csv.writer(fh)
        w.writerow(["project", "bug", "candidates", "hard", "frames", "truth_in_entry_calls", "truth_executed_in_normal_runs"] + names)
        for b, k in zip(bugs, keys):
            w.writerow([*k, b["n"], int(b["hard"]), b["frames"], int(b["truth_entry"]), int(b["truth_executed"])]
                       + [table[x][k] for x in names])
    strata = {"all": keys, "hard": [k for b, k in zip(bugs, keys) if b["hard"]],
              "observed": [k for b, k in zip(bugs, keys) if not b["hard"]],
              "hard_not_called_by_test": [k for b, k in zip(bugs, keys) if b["hard"] and not b["truth_entry"]]}
    summary = []
    for stratum, ks in strata.items():
        for x in names:
            r = np.array([table[x][k] for k in ks], float)
            summary.append([stratum, x, len(ks), *[int((r <= t).sum()) for t in (1, 5, 10)],
                            *[round(float((r <= t).mean()), 4) for t in (1, 5, 10)], round(float((1 / r).mean()), 4),
                            float(np.median(r))])
    with open(Path(out) / "summary.csv", "w") as fh:
        w = csv.writer(fh)
        w.writerow("stratum ranker bugs top1 top5 top10 top1_rate top5_rate top10_rate mrr median_rank".split())
        w.writerows(summary)
    rng = np.random.default_rng(0)
    pairs = []
    for kind, plist in (("primary", PAIRS), ("secondary", SECONDARY)):
        for a, b in plist:
            if a not in table or b not in table:
                continue
            for stratum, ks in strata.items():
                ra, rb = np.array([table[a][k] for k in ks]), np.array([table[b][k] for k in ks])
                for top in (1, 5, 10):
                    ha, hb = ra <= top, rb <= top
                    only_a, only_b = int((ha & ~hb).sum()), int((hb & ~ha).sum())
                    p = binomtest(only_a, only_a + only_b).pvalue if only_a + only_b else 1.0
                    projects = sorted({k[0] for k in ks})
                    diff = np.array([sum(int(ha[i]) - int(hb[i]) for i, k in enumerate(ks) if k[0] == q) for q in projects])
                    size = np.array([sum(k[0] == q for k in ks) for q in projects])
                    mrr = np.array([sum(1 / ra[i] - 1 / rb[i] for i, k in enumerate(ks) if k[0] == q) for q in projects])
                    draws = rng.integers(0, len(projects), (10000, len(projects)))
                    lo, hi = np.quantile(diff[draws].sum(1) / size[draws].sum(1), [0.025, 0.975])
                    mlo, mhi = np.quantile(mrr[draws].sum(1) / size[draws].sum(1), [0.025, 0.975])
                    better, worse = int((ra < rb).sum()), int((ra > rb).sum())
                    sign = binomtest(better, better + worse).pvalue if better + worse else 1.0
                    pairs.append([kind, a, b, stratum, top, len(ks), only_a, only_b, f"{p:.3g}", round(float(ha.mean() - hb.mean()), 4),
                                  round(float(lo), 4), round(float(hi), 4), round(float((1 / ra - 1 / rb).mean()), 4),
                                  round(float(mlo), 4), round(float(mhi), 4), better, worse, f"{sign:.3g}"])
    with open(Path(out) / "pairs.csv", "w") as fh:
        w = csv.writer(fh)
        w.writerow("kind a b stratum top bugs only_a only_b mcnemar_p diff diff_lo diff_hi mrr_diff mrr_lo mrr_hi rank_better rank_worse sign_p".split())
        w.writerows(pairs)
    (Path(out) / "names.json").write_text(json.dumps({f"{p}-{b}": x["names"] for (p, b), x in zip(keys, bugs)}))
    for row in summary:
        print(",".join(map(str, row)))
    print("primary pairs at top 10")
    for row in pairs:
        if row[0] == "primary" and row[4] == 10:
            print(",".join(map(str, row)))


if __name__ == "__main__":
    command, *args = sys.argv[1:]
    {"features": build, "train": train, "report": report}[command](*args)
