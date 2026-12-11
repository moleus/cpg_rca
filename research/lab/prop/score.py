"""Scoring step: the only place that reads labels.

Inputs: scores-*.parquet and aux-*.json written by the ranking jobs, labels-*.json from the prepare jobs.
Writes results.json and report.md. A case counts when at least one true service is a candidate.
For faults with two labelled services (network faults), a case is a hit when the best-ranked of them
is placed (the best rank over the true services is used).
"""
from __future__ import annotations

import argparse
import glob
import json
from pathlib import Path

import numpy as np
import pandas as pd

FAULT_TYPES = ["PodKill", "PodFailure", "ContainerKill", "MemoryStress", "CPUStress", "HTTPRequestAbort",
               "HTTPResponseAbort", "HTTPRequestDelay", "HTTPResponseDelay", "HTTPResponseReplaceBody",
               "HTTPResponsePatchBody", "HTTPRequestReplacePath", "HTTPRequestReplaceMethod",
               "HTTPResponseReplaceCode", "DNSError", "DNSRandom", "TimeSkew", "NetworkDelay", "NetworkLoss",
               "NetworkDuplicate", "NetworkCorrupt", "NetworkBandwidth", "NetworkPartition", "JVMLatency",
               "JVMReturn", "JVMException", "JVMGarbageCollector", "JVMCPUStress", "JVMMemoryStress",
               "JVMMySQLLatency", "JVMMySQLException"]


def family(fault: int) -> str:
    name = FAULT_TYPES[fault]
    for prefix, fam in (("HTTP", "HTTP"), ("DNS", "DNS"), ("Network", "Network"), ("JVM", "JVM"), ("TimeSkew", "Time")):
        if name.startswith(prefix):
            return fam
    return "Resource"


PRIMITIVES = ["random", "metric_max_z", "alert_count", "alert_count_m", "alert_count_t", "alert_count_l", "alert_count_2s",
              "log_error_change", "log_template_z", "trace_latency_z", "trace_error_change"]
STRUCTURE = ["excl_latency", "edge_evidence", "edge_gap", "spectrum", "spectrum_e", "onset_traces", "onset_metrics",
             "onset_gated"]
FUSED = ["fused_all", "fused_logs", "fused_metrics", "fused_traces", "fused_trace_struct", "fused_all_struct"]
METHODS = ["ppr", "walk", "frontier", "explain"]
BASES = ["fused_all", "fused_logs", "fused_metrics", "fused_traces"]
GRAPHS = ["trace", "static"]
CONTROLS = ["real", "rl1", "rl2", "rl3", "rev"]


def outcomes(vals: np.ndarray, truth_idx: list[int]) -> np.ndarray:
    """vals: (variants, candidates), -inf for missing. Returns (variants, 6): first, last, top1, top3, top5, rr
    for the best-placed true service."""
    best = None
    for t in truth_idx:
        own = vals[:, t:t + 1]
        above = (vals > own).sum(1)
        tied = (vals == own).sum(1)
        first, last = above + 1, above + tied
        rr = np.array([np.mean(1.0 / np.arange(f, l + 1)) for f, l in zip(first, last)])
        top = [np.maximum(0, np.minimum(last, k) - first + 1) / tied for k in (1, 3, 5)]
        row = np.column_stack([first, last, *top, rr])
        best = row if best is None else np.where((row[:, 0] < best[:, 0])[:, None], row, best)
    return best


def cluster_ci(values: np.ndarray, clusters: np.ndarray, seed: int, rounds: int = 2000):
    names, inverse = np.unique(clusters, return_inverse=True)
    sums = np.bincount(inverse, weights=values, minlength=len(names))
    sizes = np.bincount(inverse, minlength=len(names)).astype(float)
    rng = np.random.default_rng(seed)
    picks = rng.integers(0, len(names), size=(rounds, len(names)))
    means = sums[picks].sum(1) / sizes[picks].sum(1)
    return [float(np.quantile(means, 0.025)), float(np.quantile(means, 0.975))]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--scores", required=True)
    parser.add_argument("--labels", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--tag", default="full")
    args = parser.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    labels: dict = {}
    for path in sorted(glob.glob(f"{args.labels}/**/labels-*.json", recursive=True)):
        labels.update(json.loads(Path(path).read_text()))
    aux: dict = {}
    for path in sorted(glob.glob(f"{args.scores}/**/aux-*.json", recursive=True)):
        aux.update(json.loads(Path(path).read_text()))
    frame = pd.concat([pd.read_parquet(p) for p in sorted(glob.glob(f"{args.scores}/**/scores-*.parquet", recursive=True))],
                      ignore_index=True)
    variants = ["random"] + sorted(v for v in frame.variant.unique())
    vindex = {v: i for i, v in enumerate(variants)}
    frame["v"] = frame.variant.map(vindex).astype(int)
    rows, cases, skipped = [], [], []
    for cid, group in frame.groupby("case", sort=True):
        if cid not in labels or cid not in aux:
            skipped.append(cid)
            continue
        cands = aux[cid]["candidates"]
        pos = {c: i for i, c in enumerate(cands)}
        truth = [pos[s] for s in labels[cid]["service"] if s in pos]
        if not truth:
            skipped.append(cid)
            continue
        vals = np.full((len(variants), len(cands)), -np.inf)
        ci = group.svc.map(pos)
        keep = ci.notna().to_numpy()
        vals[group.v.to_numpy()[keep], ci.to_numpy()[keep].astype(int)] = group.score.to_numpy(float)[keep]
        rows.append(outcomes(vals, truth))
        cases.append(cid)
    res = np.stack(rows, axis=1)  # variants x cases x 6
    top1, top3, top5, rr = res[:, :, 2], res[:, :, 3], res[:, :, 4], res[:, :, 5]
    first = res[:, :, 0]
    n = len(cases)
    fault = np.array([labels[c]["fault_type"] for c in cases])
    fam = np.array([family(int(f)) for f in fault])
    svc_main = np.array([labels[c]["service"][0] for c in cases])
    cluster = np.array([f"{s}|{f}" for s, f in zip(svc_main, fault)])
    depth = np.array([aux[c]["depth"].get(labels[c]["service"][0], -1) for c in cases])
    nanom = np.array([aux[c]["n_anomalous_fused_all"] for c in cases])
    multi = np.array([len(labels[c]["service"]) > 1 for c in cases])
    vi = vindex
    loud_alert = first[vi["alert_count"]] == 1
    loud_fused = first[vi["fused_all"]] == 1
    strata = {"all": np.ones(n, bool), "root_loudest_alert": loud_alert, "root_not_loudest_alert": ~loud_alert,
              "root_loudest_fused": loud_fused, "root_not_loudest_fused": ~loud_fused,
              "not_loudest_both": ~loud_alert & ~loud_fused}
    for f in sorted(set(fam)):
        strata[f"family={f}"] = fam == f
    for d in (0, 1, 2, 3, 4):
        strata[f"depth={d}" if d < 4 else "depth>=4"] = (depth == d) if d < 4 else (depth >= 4)
    strata["depth=unreachable"] = depth < 0
    nonglobal = [v for v in PRIMITIVES + STRUCTURE + FUSED if v in vi]
    graph_variants = [f"{m}:{b}:{g}:{c}" for m in METHODS for b in BASES for g in GRAPHS for c in CONTROLS
                      if f"{m}:{b}:{g}:{c}" in vi]

    def stat(v: str, mask: np.ndarray, ci: bool = False):
        i = vi[v]
        entry = {"n": int(mask.sum()), "top1": float(top1[i][mask].mean()), "top3": float(top3[i][mask].mean()),
                 "top5": float(top5[i][mask].mean()), "mrr": float(rr[i][mask].mean())}
        if ci and mask.sum() > 5:
            entry["top1_ci"] = cluster_ci(top1[i][mask], cluster[mask], 11)
            entry["top3_ci"] = cluster_ci(top3[i][mask], cluster[mask], 12)
            entry["mrr_ci"] = cluster_ci(rr[i][mask], cluster[mask], 13)
        return entry

    result = {"tag": args.tag, "cases_scored": n, "cases_skipped_no_truth_candidate": len(skipped),
              "multi_service_truth_cases": int(multi.sum()),
              "candidates_median": float(np.median([len(aux[c]["candidates"]) for c in cases])),
              "strata_sizes": {k: int(v.sum()) for k, v in strata.items()}}
    # best non-graph ranking, selected on the 'all' stratum by Top-1 (selection favours the baseline)
    best_nongraph = max([v for v in nonglobal if v != "random"], key=lambda v: top1[vi[v]].mean())
    best_by_stratum = {k: max([v for v in nonglobal if v != "random"], key=lambda v: top1[vi[v]][m].mean())
                       for k, m in strata.items() if m.sum() > 5}
    result["best_nongraph_all"] = best_nongraph
    result["best_nongraph_by_stratum"] = best_by_stratum
    table = {}
    for v in nonglobal:
        table[v] = {k: stat(v, m, ci=k in ("all", "root_not_loudest_alert", "root_loudest_alert", "not_loudest_both"))
                    for k, m in strata.items()}
    result["nongraph"] = table
    # graph methods: real vs controls and vs their base
    graph_rows = {}
    for m in METHODS:
        for b in BASES:
            for g in GRAPHS:
                real = f"{m}:{b}:{g}:real"
                if real not in vi:
                    continue
                rl = [f"{m}:{b}:{g}:rl{s}" for s in (1, 2, 3)]
                entry = {}
                for k, mask in strata.items():
                    if mask.sum() < 5:
                        continue
                    ci = k in ("all", "root_not_loudest_alert", "root_loudest_alert", "not_loudest_both")
                    e = {"real": stat(real, mask, ci), "rev": stat(f"{m}:{b}:{g}:rev", mask),
                         "base": stat(b, mask, ci), "best_nongraph": stat(best_nongraph, mask)}
                    rl_top1 = np.mean([top1[vi[x]][mask] for x in rl], axis=0)
                    e["relabel_mean"] = {"top1": float(rl_top1.mean()),
                                         "top3": float(np.mean([top3[vi[x]][mask].mean() for x in rl])),
                                         "mrr": float(np.mean([rr[vi[x]][mask].mean() for x in rl])),
                                         "top1_per_seed": [float(top1[vi[x]][mask].mean()) for x in rl]}
                    a = top1[vi[real]][mask]
                    for label, other in (("vs_best_nongraph", top1[vi[best_nongraph]][mask]),
                                         ("vs_base", top1[vi[b]][mask]), ("vs_relabel", rl_top1),
                                         ("vs_reverse", top1[vi[f"{m}:{b}:{g}:rev"]][mask])):
                        d = a - other
                        e[label] = {"delta_top1": float(d.mean()),
                                    "ci": cluster_ci(d, cluster[mask], 21) if ci else None,
                                    "helped": int((d > 1e-9).sum()), "hurt": int((d < -1e-9).sum())}
                    entry[k] = e
                graph_rows[f"{m}:{b}:{g}"] = entry
    result["graph"] = graph_rows
    # per-case dump (no labels beyond rank statistics) for the key variants
    keys = ["alert_count", "fused_all", best_nongraph]
    result["case_ranks"] = {c: {"family": fam[j], "fault": FAULT_TYPES[int(fault[j])], "depth": int(depth[j]),
                                **{k: [int(first[vi[k]][j])] for k in keys}} for j, c in enumerate(cases)}
    # graph agreement
    ag = {"mean_trace_edges": float(np.mean([aux[c]["trace_edges"] for c in cases])),
          "mean_static_edges": float(np.mean([aux[c]["static_edges"] for c in cases])),
          "mean_common_edges": float(np.mean([aux[c]["common_edges"] for c in cases])),
          "mean_static_edges_among_span_services": float(np.mean([aux[c]["static_edges_among_span_services"] for c in cases])),
          "mean_common_among_span": float(np.mean([aux[c]["common_among_span"] for c in cases])),
          "mean_candidates": float(np.mean([len(aux[c]["candidates"]) for c in cases])),
          "mean_span_services": float(np.mean([aux[c]["n_span_services"] for c in cases])),
          "mean_candidates_covered_by_static": float(np.mean([aux[c]["static_nodes_covering_candidates"] for c in cases]))}
    result["graph_agreement"] = ag
    # fault family x key variants
    fam_table = {}
    for f in sorted(set(fam)):
        mask = fam == f
        fam_table[f] = {v: stat(v, mask) for v in ["random", "alert_count", "fused_all", best_nongraph]}
    result["family_nongraph"] = fam_table
    (out / f"results-{args.tag}.json").write_text(json.dumps(result, indent=1, default=float) + "\n")
    # compact markdown
    lines = [f"# Results ({args.tag}): n={n}, skipped={len(skipped)}, candidates median {result['candidates_median']}", "",
             f"best non-graph by Top-1 on all: `{best_nongraph}`", ""]
    head = ["random", "alert_count", "metric_max_z", "log_error_change", "log_template_z", "trace_latency_z",
            "trace_error_change", "excl_latency", "edge_evidence", "spectrum", "onset_gated", "fused_all", "fused_logs",
            "fused_metrics", "fused_traces", "fused_all_struct", best_nongraph]
    for sname in ("all", "root_loudest_alert", "root_not_loudest_alert", "not_loudest_both"):
        lines.append(f"## {sname} (n={int(strata[sname].sum())})")
        lines.append("| method | top1 | top3 | mrr |")
        lines.append("|---|---|---|---|")
        for v in dict.fromkeys(head):
            e = table[v][sname]
            ci = e.get("top1_ci")
            lines.append(f"| {v} | {e['top1']:.3f}" + (f" [{ci[0]:.3f},{ci[1]:.3f}]" if ci else "") +
                         f" | {e['top3']:.3f} | {e['mrr']:.3f} |")
        lines.append("")
    (out / f"report-{args.tag}.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines[:60]))


if __name__ == "__main__":
    main()
