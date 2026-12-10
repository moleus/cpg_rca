"""E22: is a code-derived service graph the same graph that traces show?

Question. Graph methods need a dependency graph. Traces give one, but only for
instrumented services and only for traffic that occurred. Code gives one without
telemetry. How well do the two agree, how much traffic do traces need before the
graph is complete, and does a fault change the observed graph?

Graphs compared with the trace graph of each case:
  ob_cpg        typed client calls in the saved Joern FLOW of Online Boutique
  ob_reference  the architecture table written by the system authors
  tt_source     URL literals and datastore hosts in Train Ticket source (regex, no CPG)
  random        the code graph with permuted service identities (chance level)

Sub-experiments (all label-free; labels are not read):
  A  per-case precision/recall of code edges against the pre-window trace graph,
     and against the union of trace graphs over all cases of the dataset
  B  learning curve: share of the union trace graph that one window of
     10, 30, 60, 120, 300 s already contains (how much traffic traces need)
  C  stability: Jaccard similarity of pre-window trace graphs between cases
  D  fault effect: edges present in the pre window that vanish in the post
     window and edges that appear, per case
Support for the code graph: high precision (its edges are real) and recall that a
short trace window does not reach. Refutation: precision near the random level.
"""
from __future__ import annotations

import itertools

import numpy as np

from research.lab import core, graphs

META = {"id": "e22", "title": "Code-derived graph against the graph seen in traces",
        "datasets": ["RE2-OB", "RE3-OB", "RE2-TT", "RE3-TT"]}


def edge_set(graph: dict) -> set:
    return {(caller, callee) for caller, callees in graph.items() for callee in callees}


def agreement(predicted: set, observed: set) -> dict:
    hit = len(predicted & observed)
    return {"precision": hit / len(predicted) if predicted else None,
            "recall": hit / len(observed) if observed else None}


def mean(values):
    values = [value for value in values if value is not None]
    return round(float(np.mean(values)), 4) if values else None


def custom(ctx):
    if not ctx.has_traces:
        return {"skipped": "no traces"}
    index, views = core.open_dataset(ctx)
    names = {"ob": ["ob_cpg", "ob_reference"], "tt": ["tt_source"]}.get(ctx.system, [])
    static = {name: edge_set(graphs.static_graph(ctx.system, name)) for name in names}
    pre_graphs, windows, changes = [], {10: [], 30: [], 60: [], 120: [], 300: []}, []
    for view in views():
        pre = edge_set(graphs.trace_graph(view, -300, 0))
        post = edge_set(graphs.trace_graph(view, 0, 180))
        pre_graphs.append(pre)
        for length in windows:
            windows[length].append(edge_set(graphs.trace_graph(view, -length, 0)))
        changes.append({"pre": len(pre), "post": len(post), "vanished": len(pre - post), "appeared": len(post - pre)})
        view.release()
    union = set().union(*pre_graphs)
    traced_callers = {caller for caller, _ in union}
    traced_nodes = traced_callers | {callee for _, callee in union}
    result = {"cases": len(pre_graphs), "union_trace_edges": len(union), "traced_callers": len(traced_callers),
              "traced_nodes": len(traced_nodes), "candidates": len(ctx.candidates)}
    result["A_code_vs_trace"] = {}
    for name, edges in static.items():
        # Code edges of callers that never emit a parent span cannot be confirmed or refuted by traces.
        visible = {edge for edge in edges if edge[0] in traced_callers}
        per_case = [agreement(visible, pre) for pre in pre_graphs]
        chance = []
        for seed in range(20):
            wrong = edge_set(graphs.relabel({c: {d: 1 for d in ds} for c, ds in graphs.static_graph(ctx.system, name).items()},
                                            ctx.candidates, seed))
            chance.append(agreement({edge for edge in wrong if edge[0] in traced_callers}, union))
        result["A_code_vs_trace"][name] = {
            "code_edges": len(edges), "code_edges_with_traced_caller": len(visible),
            "per_case_precision": mean(a["precision"] for a in per_case),
            "per_case_recall": mean(a["recall"] for a in per_case),
            "vs_union": agreement(visible, union),
            "code_edges_never_observed": sorted(map(list, visible - union))[:40],
            "observed_edges_not_in_code": sorted(map(list, union - edges))[:40],
            "random_identity_precision": mean(a["precision"] for a in chance),
            "random_identity_recall": mean(a["recall"] for a in chance),
            "code_nodes_without_any_span": sorted(graphs.nodes_of({c: {d: 1} for c, d in edges}) - traced_nodes)[:40]}
    result["B_learning_curve"] = {str(length): {"share_of_union": mean(len(g & union) / len(union) for g in graphs_)
                                                if union else None,
                                                "edges": mean(len(g) for g in graphs_)}
                                  for length, graphs_ in windows.items()}
    pairs = list(itertools.combinations(range(len(pre_graphs)), 2))[:2000]
    result["C_stability_jaccard"] = mean(len(pre_graphs[i] & pre_graphs[j]) / max(len(pre_graphs[i] | pre_graphs[j]), 1)
                                         for i, j in pairs)
    result["D_fault_effect"] = {key: mean(change[key] for change in changes) for key in ("pre", "post", "vanished", "appeared")}
    result["D_cases_with_vanished_edges"] = sum(1 for change in changes if change["vanished"] > 0)
    return result
