"""E29 (deep dive after E25): per-edge log evidence from the code graph.

Finding of E25. When the faulty service reports nothing, caller metrics plus a
service graph cannot separate it from its sibling dependencies; evidence per
EDGE (which call of the caller fails) can. Client spans give that. Logs give it
only when a log line can be tied to one outgoing call. The text of the line
often does not name the callee ("failed to send order confirmation to <mail>").
The team's CPG ties the log site to the RPC call near it on the FLOW path.

Question. Do CPG log->RPC anchors locate a service from its callers' logs,
without the telemetry of that service, and is the link (not the text) what helps?

Evidence. For an anchor (caller, message prefix, targets) the score is the
|rate z| of the caller's lines with that prefix, post against pre, split over
the targets. score(s) = max over anchors that point to s.

Variants (label-free, unmodified data)
  metric_max_z        reference
  anchor_cpg          anchors from the code graph
  anchor_perm1..3     the same anchors with targets permuted among services (wrong links)
  text_mention        source-free twin: a caller line whose text names the service
  caller_log_graph    service-level graph only: the caller's error-log z goes to every callee
custom(): oracle masking as in E25 (telemetry of the true root is hidden; labels build
the scenario and score it; nothing is fitted). Reported for all cases and for
the cases whose root has at least one anchor (coverage is reported).
Support: on anchored roots anchor_cpg is far above the wrong-link controls,
above text_mention and above caller_log_graph, with the root hidden.
"""
from __future__ import annotations

import json
import re

import numpy as np

from research.lab import core, graphs, signals
from research.lab.exp import e25_missing_telemetry as e25

META = {"id": "e29", "title": "Per-edge log evidence from CPG log-to-RPC anchors",
        "datasets": ["RE3-OB", "RE2-OB"], "baseline": "metric_max_z"}

ANCHORS = json.loads((graphs.HERE / "ob_log_anchors.json").read_text())["anchors"]
_WORDS = re.compile(r"[a-z_]+")


def normal(text: str) -> str:
    return " ".join(_WORDS.findall(text.lower()))


def anchor_scores(view, anchors):
    logs = view.logs(view.pre[0], view.post[1])
    result = {}
    if not len(logs):
        return result
    for caller in {a["service"] for a in anchors}:
        own = logs.loc[logs.service == caller]
        if not len(own):
            continue
        unique = own.message.drop_duplicates()
        keys = dict(zip(unique, unique.map(lambda m: normal(m[:160]))))
        text = own.message.map(keys)
        for anchor in (a for a in anchors if a["service"] == caller):
            hit = text.str.startswith(normal(anchor["prefix"]))
            c_pre, c_post = int((hit & (own.t < 0)).sum()), int((hit & (own.t >= 0)).sum())
            z = abs(float(signals.poisson_z(c_pre, c_post, view.pre[1] - view.pre[0], view.post[1] - view.post[0])))
            for target in anchor["targets"]:
                result[target] = max(result.get(target, 0.0), z / len(anchor["targets"]))
    return result


def permuted(seed, candidates):
    names = sorted(candidates)
    mapping = dict(zip(names, np.random.default_rng(seed).permutation(names)))
    return [{**a, "targets": [str(mapping.get(t, t)) for t in a["targets"]]} for a in ANCHORS]


def text_mention(view):
    logs = view.logs(view.pre[0], view.post[1])
    result = {}
    if not len(logs):
        return result
    lowered = logs.message.str.lower()
    for service in view.candidates:
        stem = service.replace("service", "")
        if len(stem) < 4:
            continue
        hit = lowered.str.contains(stem, regex=False) & (logs.service != service)
        c_pre, c_post = int((hit & (logs.t < 0)).sum()), int((hit & (logs.t >= 0)).sum())
        if c_pre + c_post:
            result[service] = abs(float(signals.poisson_z(c_pre, c_post, view.pre[1] - view.pre[0],
                                                          view.post[1] - view.post[0])))
    return result


def caller_log_graph(view, static):
    errors = signals.log_scores(view, errors_only=True)
    result = {}
    for caller, callees in static.items():
        for callee in callees:
            result[callee] = max(result.get(callee, 0.0), errors.get(caller, 0.0))
    return result


def rankers(ctx):
    static = graphs.static_graph(ctx.system) or {}
    variants = {"metric_max_z": lambda v: signals.metric_scores(v),
                "anchor_cpg": lambda v: anchor_scores(v, ANCHORS),
                "text_mention": text_mention,
                "caller_log_graph": lambda v: caller_log_graph(v, static)}
    for seed in (1, 2, 3):
        variants[f"anchor_perm{seed}"] = lambda v, k=seed: anchor_scores(v, permuted(k, v.candidates))
    return variants


def build(ctx):
    return rankers(ctx)


def custom(ctx):
    truth = core.load_truth(ctx)
    index, views = core.open_dataset(ctx)
    variants = rankers(ctx)
    anchored = {t for a in ANCHORS for t in a["targets"]}
    rows = {name: {"all": [], "anchored_root": []} for name in variants}
    roots = {}
    for view in views():
        root = truth[view.cid]["service"]
        roots[root] = roots.get(root, 0) + 1
        masked = e25.Masked(view, root)
        for name, function in variants.items():
            result = core.outcome(function(masked), view.candidates, root)
            rows[name]["all"].append(result)
            if root in anchored:
                rows[name]["anchored_root"].append(result)
        view.release()

    def table(outcomes):
        if not outcomes:
            return None
        return {"n": len(outcomes), "top1": round(float(np.mean([o["top1"] for o in outcomes])), 4),
                "top3": round(float(np.mean([o["top3"] for o in outcomes])), 4)}
    return {"scenario": "telemetry of the true root is hidden; labels build the scenario and score it",
            "anchors": [{k: a[k] for k in ("service", "prefix", "targets")} for a in ANCHORS],
            "root_counts": roots, "roots_with_anchor": sorted(anchored & set(roots)),
            "masked": {name: {group: table(values) for group, values in groups.items()} for name, groups in rows.items()}}
