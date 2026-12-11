"""PetShop (CLeaR 2024) metric benchmark: 4 traffic scenarios, 68 injected issues, 44 components, given dependency graph.

Each issue file has 5 points at 5-minute resolution for 7 metric kinds per component; noissue/metrics.csv is a long
fault-free series of the same scenario. The ranker compares the issue points with the fault-free series (robust z per
column) and never opens target.json. The label is the injected component (one of 5 services); the metric is not scored.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from research.lab import core, graphs, signals
from research.lab.newbench import rankers, run

KINDS = {"lat": ["latency"], "avail": ["availability", "requests"], "all": ["latency", "availability", "requests"]}


def read_metrics(path: Path) -> pd.DataFrame:
    rows = list(csv.reader(open(path)))
    cols = [(n, m, s) for n, m, s in zip(rows[0][1:], rows[1][1:], rows[2][1:])]
    data = rows[4:]
    values = pd.DataFrame([[float(x) if x != "" else np.nan for x in r[1:]] for r in data],
                          columns=pd.MultiIndex.from_tuples(cols, names=["node", "metric", "stat"]))
    values.index = [float(r[0]) for r in data]
    return values


def channel(issue: pd.DataFrame, base: pd.DataFrame, kinds: list) -> dict:
    out: dict = {}
    for (node, metric, stat), col in issue.items():
        if metric not in kinds or (node, metric, stat) not in base.columns:
            continue
        x, y = base[(node, metric, stat)].to_numpy(float), col.to_numpy(float)
        x, y = x[np.isfinite(x)], y[np.isfinite(y)]
        if len(x) < 20 or not len(y):
            continue
        sigma = max(signals.robust_sigma(x), 0.1 * abs(np.median(x)), 1e-6)
        out[node] = max(out.get(node, 0.0), abs(float(np.median(y) - np.median(x))) / sigma)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--petshop", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args(argv)
    root = Path(args.petshop) / "dataset"
    out = Path(args.out) / "petshop"
    out.mkdir(parents=True, exist_ok=True)
    results, labels = [], {}
    for scen in sorted(p.name for p in root.iterdir() if p.is_dir()):
        rows = list(csv.reader(open(root / scen / "graph.csv")))
        names = rows[0][1:]
        static = {a[0]: {names[i]: 1 for i, v in enumerate(a[1:]) if float(v) != 0} for a in rows[1:]}
        base = read_metrics(root / scen / "noissue" / "metrics.csv")
        for issue in sorted((root / scen).glob("*/issue_*")):
            truth = json.loads((issue / "target.json").read_text())  # scoring only (see below)
            data = read_metrics(issue / "metrics.csv")
            cands = sorted({n for n, _, _ in data.columns if data.xs(n, axis=1, level="node").notna().any().any()})
            cid = f"{scen}/{issue.parent.name}/{issue.name}"
            chs = {k: channel(data, base, v) for k, v in KINDS.items()}
            variants = {"rand": {c: 0.0 for c in cands}}
            g = rankers.clean(static, cands)
            sources = {"static": g}
            for seed in rankers.SEEDS:
                sources[f"static-rl{seed}"] = graphs.relabel(g, cands, seed)
            sources["static-rev"] = graphs.reverse(g)
            for src, gg in sources.items():
                variants[f"g:ppr:{src}:uniform"] = rankers.ppr(gg, {c: 1.0 for c in cands}, cands)
            for k, sc in chs.items():
                variants[f"ev:{k}"] = sc
                a = rankers.anomaly(rankers.signals.rrf([sc], cands), cands)
                a2 = {c: (sc.get(c, 0.0) / max(sc.values(), default=1.0) if max(sc.values(), default=0) > 0 else 0.0) for c in cands}
                for src, gg in sources.items():
                    for algo in ("ppr", "fr1", "frT"):
                        variants[f"g:{algo}:{src}:{k}"] = rankers.graph_scores(algo, gg, a2, cands, set(cands))
            labels[cid] = {"service": truth["root_cause"]["node"], "fault": f"{scen}|{truth['target']['metric']}", "inner": None}
            if labels[cid]["service"] not in cands:
                continue
            results.append({"cid": cid, "full": run._score(variants, cands, labels[cid]["service"])})
    stats = run.Stats(run.table_rows(results, labels, "full"), labels)
    cids = stats.cids()
    summary = {"n_cases": len(cids), "variants": run.all_rows(stats, cids), "labels": labels}
    names = {}
    for k in KINDS:
        prim = f"ev:{k}"
        graph = [f"g:{a}:static:{k}" for a in ("ppr", "fr1", "frT")]
        bg = stats.pick_best(graph, cids)
        names[k] = {"rand": stats.row("rand", cids), "primitive": stats.row(prim, cids), "best_graph": {"name": bg, **stats.row(bg, cids)}}
        algo = bg.split(":")[1]
        names[k]["wrong_seeds"] = [stats.row(f"g:{algo}:static-rl{s}:{k}", cids) for s in rankers.SEEDS]
        names[k]["reversed"] = stats.row(f"g:{algo}:static-rev:{k}", cids)
        names[k]["delta_graph_vs_primitive"] = stats.delta(bg, prim, cids)
    summary["headline"] = names
    loud = [c for c in cids if stats.piv["top1"].loc[c, "ev:all"] == 1.0]
    quiet = [c for c in cids if c not in set(loud)]
    summary["strata"] = {}
    for nm, sub in (("loud", loud), ("not_loud", quiet)):
        if sub:
            summary["strata"][nm] = {"n": len(sub), "rows": {v: stats.row(v, sub) for v in ["rand", "ev:all", "ev:lat", "g:ppr:static:all", "g:fr1:static:all", "g:frT:static:all",
                                                                                          "g:fr1:static-rl1:all", "g:fr1:static-rl2:all", "g:fr1:static-rl3:all", "g:fr1:static-rev:all", "g:ppr:static:uniform", "g:ppr:static-rl1:uniform"]}}
    for scen in sorted({l["fault"].split("|")[0] for l in labels.values()}):
        sub = stats.cids(lambda L: L["fault"].startswith(scen))
        summary.setdefault("by_scenario", {})[scen] = {"n": len(sub), "rows": {v: stats.row(v, sub) for v in ["rand", "ev:all", "g:fr1:static:all", "g:ppr:static:all", "g:ppr:static:uniform"]}}
    (out / "summary.json").write_text(json.dumps(summary, indent=1, default=float))
    print(json.dumps({"n_cases": summary["n_cases"]}))


if __name__ == "__main__":
    main()
