"""Untrained method retrieval for pre-incident FLOW snapshots. Standard library only."""

import argparse
import hashlib
import json
import math
import re
from collections import Counter
from pathlib import Path

K = 3
K1, B = 1.2, 0.75
WEIGHT = {"title": 2, "description": 1, "log": 1, "frame": 1}


def tokens(text):
    text = re.sub(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])", " ", text)
    return [s for s in re.findall(r"[^\W_]+", text.casefold()) if not s.isdecimal()]


def evidence(report):
    """Epoch seconds in a real replay. Events must already be in observation order."""
    if set(report) != {"snapshot_at", "cutoff", "events"}:
        raise ValueError("unexpected report schema")
    last, cutoff = report["snapshot_at"], report["cutoff"]
    if type(last) is not int or type(cutoff) is not int or last > cutoff:
        raise ValueError("invalid snapshot time or cutoff")
    query, frames = {}, []
    for event in report["events"]:
        if set(event) != {"at", "kind", "text"}:
            raise ValueError("unexpected evidence schema")
        at, kind, value = event["at"], event["kind"], event["text"]
        if type(at) is not int or not last <= at <= cutoff:
            raise ValueError("out-of-order or out-of-window evidence")
        if kind not in WEIGHT or not isinstance(value, str):
            raise ValueError("invalid evidence type")
        last = at
        if kind == "frame" and value not in frames:
            frames.append(value)
        for word in tokens(value):
            query[word] = max(query.get(word, 0), WEIGHT[kind])
    return query, frames


def documents(flows):
    """One service and build per call. Collapse identical definitions across entrypoints."""
    docs = {}
    for flow in flows:
        for name, method in flow["methods"].items():
            nodes = method["nodes"]
            code = "\n".join((n["code"] or "") for n in nodes)
            calls = frozenset(c for n in nodes for c in n["internal_callee_full_names"])
            definition = (method["method_node_id"], code, calls)
            if name in docs and docs[name] != definition:
                raise ValueError(f"conflicting method definitions for {name}")
            docs[name] = definition
    if not docs:
        raise ValueError("empty candidate set")
    return docs


def bm25(docs, query, fielded):
    fields = {}
    df = Counter()
    for name, (_, code, _) in docs.items():
        a, b = Counter(tokens(name)), Counter(tokens(code))
        df.update(a.keys() | b.keys())
        fields[name] = (a, b) if fielded else (a + b,)
    n = len(fields)
    boosts = (2, 1) if fielded else (1,)
    means = [sum(f[i].total() for f in fields.values()) / n for i in range(len(boosts))]
    idfs = {t: math.log1p((n - df[t] + 0.5) / (df[t] + 0.5))
            for t in sorted(query) if df[t]}
    scores = {}
    for name, parts in fields.items():
        scales = [w / (1 - B + B * p.total() / avg) if avg else 0
                  for w, p, avg in zip(boosts, parts, means)]
        score = 0.0
        for t, idf in idfs.items():
            tf = sum(s * p[t] for s, p in zip(scales, parts))
            score += (query[t] if fielded else 1) * idf * tf * (K1 + 1) / (tf + K1)
        scores[name] = score
    return scores


def predict(flows, report, controls=False):
    """Return bounded predictions without any oracle, mutation ID or outcome metadata."""
    query, frames = evidence(report)
    docs = documents(flows)
    ids = sorted(docs, key=lambda x: hashlib.sha256(x.encode()).digest())
    index = {x: i for i, x in enumerate(ids)}
    flat = bm25(docs, query, False)
    field = bm25(docs, query, True)
    stack = [x for x in frames if x in docs]

    def select(key, active):
        if not active:
            return {"top": [], "tie_at_k": False}
        order = sorted(ids, key=key)
        boundary = len(order) > K and key(order[K-1]) == key(order[K])
        return {"top": order[:K], "tie_at_k": boundary}

    result = {"flat": select(lambda x: -flat[x], any(flat.values())),
              "field": select(lambda x: -field[x], any(field.values()))}
    seeds = stack or result["field"]["top"][:1]

    def rerank(front, boost):
        priorities = {x: i for i, x in enumerate(front)}
        return select(lambda x: (priorities.get(x, len(front)), x not in boost, -field[x]),
                      bool(seeds))

    result["exact"] = rerank(stack, set())
    targets = {index[y] for x in seeds for y in docs[x][2] if y in docs and y != x}
    for shift in range(len(ids) if controls else 1):
        neighbors = {ids[(i + shift) % len(ids)] for i in targets}
        result[f"shift_{shift}" if shift else "calls"] = rerank(seeds, neighbors)
    return result


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("report", type=Path)
    cli.add_argument("flows", nargs="+", type=Path)
    args = cli.parse_args()
    inputs = (json.loads(path.read_text(encoding="utf-8")) for path in args.flows)
    print(json.dumps(predict(inputs, json.loads(args.report.read_text(encoding="utf-8"))),
                     indent=2))
