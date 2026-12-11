"""Merge per-instance JSON lines, compute tie-aware metrics, bootstrap intervals, summary.md / summary.json."""
import glob
import gzip
import json
import os
import sys
from collections import defaultdict

import numpy as np

from .metrics import METRIC_NAMES, metric_vector

B = 1000
BASE = ["random", "path_mention", "bm25_text", "symbol_mention", "fused_text", "ctl_popularity_degree", "ctl_popularity_size"]
HEAD_CTL = ["g_ppr_und_d85_F", "g_ppr_und_d85_E", "g_ppr_und_d85_B", "g_nbr_E", "g_rerank_und_l05_F", "g_rerank_und_l05_E", "g_rerank_und_l05_B",
            "g_rrfppr_und_d85_B", "g_rrfppr_und_d85_F", "g_scope1_E_bm", "g_scope2_E_bm", "g_scope1_E_fu"]
NM = 8  # metrics with intervals (all but erank)


def load(paths):
    recs = []
    for p in sorted(paths):
        with gzip.open(p, "rt") as fh:
            for l in fh:
                recs.append(json.loads(l))
    return recs


def method_tuple(rec, level, name):
    rk = rec["ranks"].get(level, {})
    if name in rk:
        return rk[name]
    base = name.split(":")[-1]
    if "_E" in base and base.endswith("_bm") and "bm25_text" in rk:
        return rk["bm25_text"]  # no explicit seed in this instance: the variant equals its text base
    if "_E" in base and (base.endswith("_E") or base.endswith("_fu")) and "fused_text" in rk:
        return rk["fused_text"]
    return None


def build(recs):
    names = {"file": set(), "fn": set()}
    for r in recs:
        for lv in names:
            names[lv].update(r["ranks"].get(lv, {}).keys())
    for lv in names:
        extra = {m for m in names[lv] if ":" in m or m.startswith("g_")}
        names[lv] |= extra
    M = {}
    for lv in names:
        allm = set(names[lv])
        for m in list(allm):
            if m.startswith("g_"):
                for c in ("ctl_rewired_s1", "ctl_rewired_s2", "ctl_rewired_s3", "ctl_relabel_s1", "ctl_relabel_s2", "ctl_relabel_s3", "ctl_reversed"):
                    allm.add(c + ":" + m)
        M[lv] = {}
        for m in sorted(allm):
            arr = np.full((len(recs), 9), np.nan)
            ok = False
            for i, r in enumerate(recs):
                t = method_tuple(r, lv, m)
                if t is not None and lv in r["ranks"] and r["ranks"][lv]:
                    arr[i] = metric_vector(tuple(t))
                    ok = True
            if ok:
                M[lv][m] = arr
    return M


def strata(recs, level):
    S = {}
    has = np.array([bool(r["ranks"].get(level)) for r in recs])
    f = lambda fn: np.array([bool(fn(r)) for r in recs]) & has
    S["all"] = f(lambda r: True)
    for s in ("loud", "middle", "hidden"):
        S[s] = f(lambda r, s=s: r["stratum"] == s)
    S["traceback"] = f(lambda r: r["has_tb"])
    S["no_traceback"] = f(lambda r: not r["has_tb"])
    for t in ("deepest", "frame", "none"):
        S["tb_gold_" + t] = f(lambda r, t=t: r["tb_rel"] == t)
    S["hidden_traceback"] = S["hidden"] & S["traceback"]
    S["hidden_no_traceback"] = S["hidden"] & S["no_traceback"]
    S["seedE_available"] = f(lambda r: r["seedE_files" if level == "file" else "seedE_fns"] > 0)
    S["hidden_seedE_available"] = S["hidden"] & S["seedE_available"]
    if level == "fn":
        S["fn_named"] = f(lambda r: r.get("fn_named"))
        S["fn_unnamed"] = f(lambda r: r.get("fn_named") is False)
    for repo in sorted({r["repo"] for r in recs}):
        S["repo:" + repo] = f(lambda r, repo=repo: r["repo"] == repo)
        S["repo_hidden:" + repo] = f(lambda r, repo=repo: r["repo"] == repo and r["stratum"] == "hidden")
    return {k: v for k, v in S.items() if v.sum() > 0}


def ci(boot):
    return [float(np.percentile(boot, 2.5)), float(np.percentile(boot, 97.5))]


def boot_stats(X, idx):
    """X: (n, NM) per-instance values. Returns mean and 95% interval for each metric."""
    mean = X.mean(0)
    bm = X[idx].mean(1)
    return mean, np.percentile(bm, 2.5, axis=0), np.percentile(bm, 97.5, axis=0)


def pack(mean, lo, hi):
    return {METRIC_NAMES[j]: [round(float(mean[j]), 4), round(float(lo[j]), 4), round(float(hi[j]), 4)] for j in range(len(mean))}


def family_mean(Ml, prefix, v):
    arrs = [Ml[f"{prefix}{s}:{v}"] for s in (1, 2, 3) if f"{prefix}{s}:{v}" in Ml]
    return np.mean(arrs, axis=0) if arrs else None


def analyse(recs, M):
    out = {}
    rng = np.random.default_rng(0)
    for lv in ("file", "fn"):
        Ml = M[lv]
        out[lv] = {}
        graph = sorted(m for m in Ml if m.startswith("g_"))
        for sname, mask in strata(recs, lv).items():
            ii = np.nonzero(mask)[0]
            n = len(ii)
            idx = rng.integers(0, n, size=(B, n))
            res = {"n": int(n), "methods": {}}
            Ff = Ml["fused_text"][ii]
            for m in BASE + graph:
                if m not in Ml:
                    continue
                X = Ml[m][ii]
                mean, lo, hi = boot_stats(X[:, :NM], idx)
                e = {"value": pack(mean, lo, hi)}
                d = X[:, :NM] - Ff[:, :NM]
                e["delta_fused"] = pack(*boot_stats(d, idx))
                if "bm25_text" in Ml:
                    e["delta_bm25"] = pack(*boot_stats(X[:, :NM] - Ml["bm25_text"][ii][:, :NM], idx))
                e["helped"] = int((X[:, 8] < Ff[:, 8] - 1e-9).sum())
                e["hurt"] = int((X[:, 8] > Ff[:, 8] + 1e-9).sum())
                if m.startswith("g_"):
                    for fam, key in (("ctl_rewired_s", "rewired"), ("ctl_relabel_s", "relabel")):
                        c = family_mean(Ml, fam, m)
                        if c is not None:
                            c = c[ii]
                            e["control_" + key] = pack(*boot_stats(c[:, :NM], idx))
                            e["delta_" + key] = pack(*boot_stats(X[:, :NM] - c[:, :NM], idx))
                    r = Ml.get("ctl_reversed:" + m)
                    if r is not None:
                        r = r[ii]
                        e["control_reversed"] = pack(*boot_stats(r[:, :NM], idx))
                        e["delta_reversed"] = pack(*boot_stats(X[:, :NM] - r[:, :NM], idx))
                res["methods"][m] = e
            out[lv][sname] = res
    return out


def f3(x):
    return f"{x:.3f}"


def fmt_ci(v):
    return f"{v[0]:+.3f} [{v[1]:+.3f},{v[2]:+.3f}]"


def table(res, level, sname):
    r = res[level][sname]
    lines = [f"\n#### {level} level, stratum `{sname}` (n={r['n']})\n",
             "| method | Top1 | Top3 | Top5 | Top10 | MRR [95% CI] | dMRR vs fused_text | dMRR vs bm25_text | dMRR vs rewired | dMRR vs relabel | dTop3 vs rewired | helped/hurt vs fused |",
             "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for m, e in r["methods"].items():
        v = e["value"]
        row = [m, f3(v["top1"][0]), f3(v["top3"][0]), f3(v["top5"][0]), f3(v["top10"][0]),
               f"{v['mrr'][0]:.3f} [{v['mrr'][1]:.3f},{v['mrr'][2]:.3f}]"]
        row.append(fmt_ci(e["delta_fused"]["mrr"]) if m != "fused_text" else "-")
        row.append(fmt_ci(e["delta_bm25"]["mrr"]) if m != "bm25_text" and "delta_bm25" in e else "-")
        row.append(fmt_ci(e["delta_rewired"]["mrr"]) if "delta_rewired" in e else "-")
        row.append(fmt_ci(e["delta_relabel"]["mrr"]) if "delta_relabel" in e else "-")
        row.append(fmt_ci(e["delta_rewired"]["top3"]) if "delta_rewired" in e else "-")
        row.append(f"{e['helped']}/{e['hurt']}" if m != "fused_text" else "-")
        lines.append("| " + " | ".join(row) + " |")
        if m in HEAD_CTL:
            for key in ("rewired", "relabel", "reversed"):
                c = e.get("control_" + key)
                if c:
                    lines.append("| &nbsp;&nbsp;ctl_" + key + " mean of " + m + " | " + " | ".join(
                        [f3(c["top1"][0]), f3(c["top3"][0]), f3(c["top5"][0]), f3(c["top10"][0]),
                         f"{c['mrr'][0]:.3f} [{c['mrr'][1]:.3f},{c['mrr'][2]:.3f}]", "-", "-", "-", "-", "-", "-"]) + " |")
    return "\n".join(lines)


def oracle_table(recs):
    lines = ["\n### Oracle: gold files within h undirected hops of files named in the issue (explicit seeds)\n",
             "Fraction of gold files within h hops (mean over instances that have at least one explicit seed); "
             "the second number is the share of instances where any gold file is within h hops.\n",
             "| stratum | n | graph | h=0 | h<=1 | h<=2 |", "|---|---|---|---|---|---|"]
    for sname in ("all", "loud", "middle", "hidden"):
        rs = [r for r in recs if r["oracle"] and (sname == "all" or r["stratum"] == sname)]
        if not rs:
            continue
        for g in ("real", "rew", "rel"):
            cells = []
            for h in range(3):
                if g == "real":
                    fr = np.mean([r["oracle"]["real"][h][0] for r in rs])
                    an = np.mean([r["oracle"]["real"][h][1] for r in rs])
                else:
                    pre = g
                    fr = np.mean([np.mean([r["oracle"][f"{pre}{s}"][h][0] for s in (1, 2, 3)]) for r in rs])
                    an = np.mean([np.mean([r["oracle"][f"{pre}{s}"][h][1] for s in (1, 2, 3)]) for r in rs])
                cells.append(f"{fr:.3f} / {an:.3f}")
            lines.append(f"| {sname} | {len(rs)} | {'real' if g == 'real' else ('rewired' if g == 'rew' else 'relabelled')} | " + " | ".join(cells) + " |")
    return "\n".join(lines)


def stats_table(recs):
    by = defaultdict(list)
    for r in recs:
        by[r["repo"]].append(r)
    lines = ["\n### Graph statistics (mean per instance)\n",
             "| repo | n | files | file edges (imp/call/inh) | functions | fn+class nodes | fn edges (call/inh/cont) | call sites | resolved fraction | unparsed files |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    for repo, rs in sorted(by.items()):
        g = lambda k: np.mean([r["gstats"].get(k, 0) for r in rs])
        tot = g("calls_total")
        res = tot - g("calls_unresolved")
        lines.append(f"| {repo} | {len(rs)} | {g('file_nodes'):.0f} | {g('file_edges_imp'):.0f}/{g('file_edges_call'):.0f}/{g('file_edges_inh'):.0f} | "
                     f"{g('fn_cand'):.0f} | {g('fn_nodes'):.0f} | {g('fn_edges_call'):.0f}/{g('fn_edges_inh'):.0f}/{g('fn_edges_cont'):.0f} | "
                     f"{tot:.0f} | {res / max(tot, 1):.3f} | {g('files_unparsed'):.1f} |")
    rules = {k: np.mean([r["gstats"].get(k, 0) for r in recs]) for k in ("calls_res_local", "calls_res_import", "calls_res_self", "calls_res_unique")}
    lines.append("\nMean resolved call sites per instance by rule: " + ", ".join(f"{k[10:]}={v:.0f}" for k, v in rules.items()))
    return "\n".join(lines)


def counts_table(recs):
    lines = ["\n### Case counts\n", "| repo | n | loud | middle | hidden | traceback | gold named | with fn label |", "|---|---|---|---|---|---|---|---|"]
    by = defaultdict(list)
    for r in recs:
        by[r["repo"]].append(r)
    by["ALL"] = recs
    for repo, rs in sorted(by.items()):
        c = lambda f: sum(1 for r in rs if f(r))
        lines.append(f"| {repo} | {len(rs)} | {c(lambda r: r['stratum'] == 'loud')} | {c(lambda r: r['stratum'] == 'middle')} | "
                     f"{c(lambda r: r['stratum'] == 'hidden')} | {c(lambda r: r['has_tb'])} | {c(lambda r: r['gold_named'])} | {c(lambda r: bool(r['ranks'].get('fn')))} |")
    return "\n".join(lines)


def main():
    src, out = sys.argv[1], sys.argv[2]
    os.makedirs(out, exist_ok=True)
    dsets = sys.argv[3].split(",") if len(sys.argv) > 3 else None
    paths = glob.glob(os.path.join(src, "**", "*.jsonl.gz"), recursive=True)
    recs = load(paths)
    if dsets:
        recs = [r for r in recs if r["dataset"] in dsets]
    recs.sort(key=lambda r: (r["dataset"], r["id"]))
    metas = [json.load(open(p)) for p in glob.glob(os.path.join(src, "**", "*.meta.json"), recursive=True)]
    M = build(recs)
    res = analyse(recs, M)
    md = ["# SWE-bench localisation: does a code graph help?\n",
          f"Instances scored: {len(recs)}. Datasets: {sorted({r['dataset'] for r in recs})}. "
          "Metrics are exact expectations under random tie-breaking inside tie groups; intervals are 1000-sample bootstrap percentile 95% intervals over instances. "
          "Strata use gold labels at scoring time only. Graph rows with explicit seeds (`_E`) fall back to fused_text when an instance has no explicit seed."]
    md.append("\n### Jobs\n\n| dataset | repo | in dataset | selected | scored | dropped | truncated | seconds |\n|---|---|---|---|---|---|---|---|")
    for m in sorted(metas, key=lambda m: (m["dataset"], m["repo"])):
        md.append(f"| {m['dataset']} | {m['repo']} | {m['n_in_dataset']} | {m['n_selected']} | {m['done']} | {m['dropped']} | {m['truncated']} | {m['seconds']} |")
    md.append(counts_table(recs))
    md.append(stats_table(recs))
    md.append(oracle_table(recs))
    main_strata = ["all", "loud", "middle", "hidden", "traceback", "no_traceback", "tb_gold_deepest", "tb_gold_frame", "tb_gold_none",
                   "hidden_traceback", "hidden_no_traceback", "seedE_available", "hidden_seedE_available", "fn_named", "fn_unnamed"]
    for lv in ("file", "fn"):
        md.append(f"\n## {lv} level\n")
        for s in main_strata:
            if s in res[lv]:
                md.append(table(res, lv, s))
    md.append("\n## Per repository (all cases, then hidden stratum)\n")
    for lv in ("file", "fn"):
        for s in res[lv]:
            if s.startswith("repo:") or s.startswith("repo_hidden:"):
                r = res[lv][s]
                if r["n"] < 3:
                    continue
                keep = {m: e for m, e in r["methods"].items() if m in ("random", "bm25_text", "fused_text", "g_ppr_und_d85_F", "g_rerank_und_l05_F", "g_nbr_E")}
                md.append(table({lv: {s: {"n": r["n"], "methods": keep}}}, lv, s))
    open(os.path.join(out, "summary.md"), "w").write("\n".join(md) + "\n")
    json.dump({"n": len(recs), "metas": metas, "results": res}, open(os.path.join(out, "summary.json"), "w"))
    # per-instance ranks for re-stratification
    with gzip.open(os.path.join(out, "per_instance.jsonl.gz"), "wt") as fh:
        for r in recs:
            fh.write(json.dumps(r) + "\n")
    print("done", len(recs))


if __name__ == "__main__":
    main()
