"""Service dependency graphs: observed in traces, derived from code, controls.

A graph is {caller: {callee: weight}}. An edge caller -> callee means that the
caller depends on the callee, so a fault in the callee can appear in the caller.
"""
from __future__ import annotations

import json
from pathlib import Path
import re

import numpy as np
import pandas as pd

HERE = Path(__file__).parent / "graphdata"
_OP_SERVICE = re.compile(r"([A-Za-z]+Service)/")


def op_target(op: str, candidates) -> str | None:
    """Online Boutique client spans name the callee: 'hipstershop.CartService/GetCart'."""
    match = _OP_SERVICE.search(op or "")
    if not match:
        return None
    name = match.group(1).lower()
    return name if name in candidates else None


def trace_edges(spans: pd.DataFrame, candidates) -> pd.DataFrame:
    """One row per cross-service call: caller, callee, t, duration, status, child duration.

    A call is a child span whose parent span is in another service. For client
    spans without an exported server span, the callee comes from the operation
    name when it names a known service.
    """
    columns = ["caller", "callee", "t", "duration", "status", "traceID", "op"]
    if spans.empty:
        return pd.DataFrame(columns=columns)
    parents = spans[["spanID", "service"]].drop_duplicates("spanID").rename(
        columns={"spanID": "parentSpanID", "service": "caller"})
    joined = spans.loc[spans.parentSpanID != ""].merge(parents, on="parentSpanID", how="inner")
    cross = joined.loc[joined.caller != joined.service]
    direct = cross.rename(columns={"service": "callee"})[columns]
    targets = spans.op.map(lambda op: op_target(op, candidates))
    named = spans.loc[targets.notna()].assign(callee=targets[targets.notna()])
    named = named.loc[named.callee != named.service].rename(columns={"service": "caller"})[columns]
    covered = set(zip(direct.caller, direct.callee))
    named = named.loc[[pair not in covered for pair in zip(named.caller, named.callee)]]
    return pd.concat([direct, named], ignore_index=True)


def trace_graph(view, lo=None, hi=None) -> dict:
    """Graph observed in the spans of [lo, hi); the default is the pre window."""
    lo = view.pre[0] if lo is None else lo
    hi = view.pre[1] if hi is None else hi
    edges = trace_edges(view.traces(lo, hi), view.candidates)
    graph: dict = {}
    for (caller, callee), count in edges.groupby(["caller", "callee"]).size().items():
        graph.setdefault(caller, {})[callee] = int(count)
    return graph


def static_graph(system: str, name: str | None = None) -> dict | None:
    """Code-derived graph saved in graphdata/, or None when there is none."""
    default = {"ob": "ob_cpg", "tt": "tt_source"}.get(system)
    path = HERE / f"{name or default}.json"
    if not path.exists():
        return None
    payload = json.loads(path.read_text())
    return {caller: {callee: 1 for callee in callees} for caller, callees in payload["edges"].items()}


def nodes_of(graph: dict) -> set:
    return set(graph) | {callee for callees in graph.values() for callee in callees}


def relabel(graph: dict, candidates, seed: int) -> dict:
    """Control: permute service identities. Degree multisets stay; links become wrong."""
    names = sorted(candidates)
    shuffled = list(np.random.default_rng(seed).permutation(names))
    mapping = dict(zip(names, shuffled))
    result: dict = {}
    for caller, callees in graph.items():
        for callee, weight in callees.items():
            a, b = mapping.get(caller, caller), mapping.get(callee, callee)
            if a != b:
                result.setdefault(a, {})[b] = weight
    return result


def reverse(graph: dict) -> dict:
    result: dict = {}
    for caller, callees in graph.items():
        for callee, weight in callees.items():
            result.setdefault(callee, {})[caller] = weight
    return result


def descendants(graph: dict, start: str) -> set:
    seen, stack = set(), [start]
    while stack:
        for callee in graph.get(stack.pop(), {}):
            if callee not in seen:
                seen.add(callee)
                stack.append(callee)
    return seen


def edge_agreement(predicted: dict, observed: dict) -> dict:
    a = {(u, v) for u, vs in predicted.items() for v in vs}
    b = {(u, v) for u, vs in observed.items() for v in vs}
    hit = len(a & b)
    return {"predicted": len(a), "observed": len(b), "common": hit,
            "precision": hit / len(a) if a else None, "recall": hit / len(b) if b else None,
            "only_predicted": sorted(map(list, a - b)), "only_observed": sorted(map(list, b - a))}
