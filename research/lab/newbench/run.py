"""Run every ranker on the prepared Nezha cases, score against labels (a separate step), write tables.

python -m research.lab.newbench.run --store store --system ob --out out
"""
from __future__ import annotations

import argparse
import json
import multiprocessing as mp
import sys
import traceback
from pathlib import Path

import numpy as np
import pandas as pd

from research.lab import core, graphs
from research.lab.newbench import finegrain, rankers

RESOURCE = {"cpu_consumed", "cpu_contention", "network_delay"}
CODE = {"return", "exception"}
GLOBAL: dict = {}


def _init(store, system):
    GLOBAL["store"], GLOBAL["system"] = Path(store) / system, system
    GLOBAL["static"] = graphs.static_graph("ob" if system == "ob" else "tt")


def _score(variants: dict, cands: list, truth: str) -> dict:
    out = {}
    for name, scores in variants.items():
        o = core.outcome(scores, cands, truth)
        out[name] = (o["top1"], o["top3"], o["top5"], o["rr"], o["first"])
    return out


def process(args):
    """Rankers first (label-free); labels are used afterwards to score and, for the mask study, to choose the hidden service."""
    info, label = args
    store = GLOBAL["store"]
    result = {"cid": info["cid"], "full": None, "masked": None, "fine": None, "error": None}
    try:
        folder, normal = store / "case" / info["cid"], store / "normal" / info["day"]
        case = rankers.Case(folder, normal, info)
        variants, _ = rankers.all_variants(case, GLOBAL["static"])
        cands = case.candidates
        result["full"] = _score(variants, cands, label["service"])
        masked_case = rankers.Case(folder, normal, info, hidden=label["service"])
        mvariants, _ = rankers.all_variants(masked_case, GLOBAL["static"])
        result["masked"] = _score(mvariants, cands, label["service"])
        inner = label.get("inner")
        if inner and "(" not in inner:
            units, uvars, text = finegrain.unit_variants(case, variants)
            hits = [u for u in units if finegrain.matches(inner, label["service"], u, text.get(u, ""))]
            result["fine"] = {"n_units": len(units), "n_hits": len(hits), "scores": {}}
            if hits:
                for name, scores in uvars.items():
                    best = max(hits, key=lambda u: (scores.get(u, -np.inf), str(u)))
                    o = core.outcome({u: scores.get(u, -np.inf) for u in units}, units, best)
                    result["fine"]["scores"][name] = (o["top1"], o["top3"], o["top5"], o["rr"], o["first"])
    except Exception:
        result["error"] = traceback.format_exc()[-1500:]
    return result


def table_rows(results: list, labels: dict, mode: str) -> pd.DataFrame:
    rows = []
    for r in results:
        block = r.get(mode)
        if not block:
            continue
        for name, (t1, t3, t5, rr, first) in block.items():
            rows.append((r["cid"], name, t1, t3, t5, rr, first))
    return pd.DataFrame(rows, columns=["cid", "variant", "top1", "top3", "top5", "mrr", "first"])


class Stats:
    def __init__(self, frame: pd.DataFrame, labels: dict):
        self.frame, self.labels = frame, labels
        self.piv = {m: frame.pivot(index="cid", columns="variant", values=m) for m in ("top1", "top3", "top5", "mrr")}

    def cids(self, pick=None):
        c = sorted(self.piv["top1"].index)
        return [x for x in c if pick is None or pick(self.labels[x])]

    def row(self, variant: str, cids: list, seed: int = 7) -> dict:
        if variant not in self.piv["top1"] or not cids:
            return {}
        v1 = self.piv["top1"].loc[cids, variant].to_numpy(float)
        fam = [f"{self.labels[c]['service']}|{self.labels[c]['fault']}" for c in cids]
        ci = core.cluster_bootstrap(v1, fam, seed)
        return {"n": len(cids), "top1": float(v1.mean()), "top1_ci": [round(ci[0], 3), round(ci[1], 3)],
                "top3": float(self.piv["top3"].loc[cids, variant].mean()), "top5": float(self.piv["top5"].loc[cids, variant].mean()),
                "mrr": float(self.piv["mrr"].loc[cids, variant].mean())}

    def delta(self, a: str, b: str, cids: list, seed: int = 11) -> dict:
        if a not in self.piv["top1"] or b not in self.piv["top1"] or not cids:
            return {}
        d = (self.piv["top1"].loc[cids, a] - self.piv["top1"].loc[cids, b]).to_numpy(float)
        fam = [f"{self.labels[c]['service']}|{self.labels[c]['fault']}" for c in cids]
        ci = core.cluster_bootstrap(d, fam, seed)
        return {"delta_top1": float(d.mean()), "ci": [round(ci[0], 3), round(ci[1], 3)]}

    def pick_best(self, names: list, cids: list):
        scored = [(self.piv["top1"].loc[cids, n].mean(), self.piv["mrr"].loc[cids, n].mean(), n) for n in names if n in self.piv["top1"]]
        return max(scored)[2] if scored else None


def headline(stats: Stats, cids: list) -> dict:
    """Per evidence set: primitive, best non-graph, best graph (real graphs), wrong-graph and reversed controls of that same method."""
    out = {}
    for s in ("logs", "traces", "metrics", "lt", "all", "logs_new"):
        prim = f"ev:{rankers.PRIMITIVE[s]}"
        nongraph = [f"ev:{c}" for c in rankers.SETS[s]] + [f"set:{s}"]
        graph = [f"g:{a}:{src}:{s}" for a in rankers.ALGOS for src in ("trace", "static")]
        bn, bg = stats.pick_best(nongraph, cids), stats.pick_best(graph, cids)
        entry = {"rand": stats.row("rand", cids), "primitive": {"name": prim, **stats.row(prim, cids)},
                 "best_nongraph": {"name": bn, **stats.row(bn, cids)}, "best_graph": {"name": bg, **stats.row(bg, cids)}}
        if bg:
            _, algo, src, _ = bg.split(":")
            wrong = [f"g:{algo}:{src}-rl{k}:{s}" for k in rankers.SEEDS]
            rows = [stats.row(w, cids) for w in wrong]
            rows = [r for r in rows if r]
            if rows:
                entry["wrong_graph_mean"] = {"names": wrong, "n": rows[0]["n"], **{k: float(np.mean([r[k] for r in rows]))
                                                                                    for k in ("top1", "top3", "mrr")},
                                             "top1_max_over_seeds": float(max(r["top1"] for r in rows))}
            entry["reversed"] = {"name": f"g:{algo}:{src}-rev:{s}", **stats.row(f"g:{algo}:{src}-rev:{s}", cids)}
            entry["delta_graph_vs_best_nongraph"] = stats.delta(bg, bn, cids)
            entry["delta_graph_vs_wrong_seed1"] = stats.delta(bg, f"g:{algo}:{src}-rl1:{s}", cids)
        out[s] = entry
    return out


def all_rows(stats: Stats, cids: list) -> dict:
    return {v: stats.row(v, cids) for v in sorted(stats.piv["top1"].columns)}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--store", required=True)
    ap.add_argument("--system", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--procs", type=int, default=4)
    args = ap.parse_args(argv)
    store = Path(args.store) / args.system
    cases = json.loads((store / "cases.json").read_text())
    labels = json.loads((store / "labels.json").read_text())  # read here only to pass to the scoring step
    if args.limit:
        cases = cases[:args.limit]
    out = Path(args.out) / args.system
    out.mkdir(parents=True, exist_ok=True)
    jobs = [(c, labels[c["cid"]]) for c in cases]
    with mp.Pool(args.procs, initializer=_init, initargs=(args.store, args.system)) as pool:
        results = pool.map(process, jobs, chunksize=1)
    errors = [r for r in results if r["error"]]
    for r in errors[:5]:
        print("ERROR", r["cid"], r["error"], file=sys.stderr)
    results = [r for r in results if not r["error"]]
    summary = {"system": args.system, "n_cases": len(results), "n_errors": len(errors), "labels": {c: labels[c] for c in labels}}
    for mode in ("full", "masked"):
        stats = Stats(table_rows(results, labels, mode), labels)
        cids = stats.cids()
        block = {"headline": headline(stats, cids), "variants": all_rows(stats, cids)}
        strata = {}
        for name, pick in {"resource": lambda L: L["fault"] in RESOURCE, "code": lambda L: L["fault"] in CODE,
                           **{f: (lambda f: lambda L: L["fault"] == f)(f) for f in sorted(RESOURCE | CODE)}}.items():
            sub = stats.cids(pick)
            if sub:
                strata[name] = {"n": len(sub), "headline": headline(stats, sub)}
        # loud = the root is the sole top service of the fused all-evidence ranking (labels used here only to define the stratum)
        loud = [c for c in cids if stats.piv["top1"].loc[c, "set:all"] == 1.0]
        quiet = [c for c in cids if c not in set(loud)]
        for name, sub in (("loud_all", loud), ("not_loud_all", quiet)):
            if sub:
                strata[name] = {"n": len(sub), "headline": headline(stats, sub)}
        lloud = [c for c in cids if stats.piv["top1"].loc[c, "ev:m_max"] == 1.0]
        lq = [c for c in cids if c not in set(lloud)]
        for name, sub in (("loud_metric", lloud), ("not_loud_metric", lq)):
            if sub:
                strata[name] = {"n": len(sub), "headline": headline(stats, sub)}
        block["strata"] = strata
        summary[mode] = block
        stats.frame.to_csv(out / f"per_case_{mode}.csv.gz", index=False)
    # fine-grained
    fine = [r for r in results if r["fine"]]
    fsum = {"code_cases_with_label_in_logs": len(fine), "matched": sum(1 for r in fine if r["fine"]["n_hits"] > 0),
            "units_median": float(np.median([r["fine"]["n_units"] for r in fine])) if fine else None}
    ff = pd.DataFrame([(r["cid"], n, *v) for r in fine for n, v in r["fine"]["scores"].items()],
                      columns=["cid", "variant", "top1", "top3", "top5", "mrr", "first"])
    if len(ff):
        fs = Stats(ff, labels)
        fc = fs.cids()
        fsum["variants"] = {v: fs.row(v, fc) for v in sorted(fs.piv["top1"].columns)}
        for name, pick in {"return": lambda L: L["fault"] == "return", "exception": lambda L: L["fault"] == "exception"}.items():
            sub = fs.cids(pick)
            fsum[name] = {"n": len(sub), "variants": {v: fs.row(v, sub) for v in sorted(fs.piv["top1"].columns)}}
        ff.to_csv(out / "per_case_fine.csv.gz", index=False)
    summary["fine"] = fsum
    (out / "summary.json").write_text(json.dumps(summary, indent=1, default=float))
    print(json.dumps({k: summary[k] for k in ("system", "n_cases", "n_errors")}))
    if len(errors) > len(cases) // 4:
        sys.exit(1)


if __name__ == "__main__":
    main()
