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
        "datasets": ["RE3-OB", "RE2-OB", "RE3-TT", "RE2-TT"], "baseline": "metric_max_z"}

# ob: log sites tied to typed RPC calls by the team's Joern FLOW (6 anchors).
# tt: LOGGER messages and URL literals of the same Java method, regular expressions (197 anchors);
#     a coarser, Joern-free approximation of the same link, see tools/tt_log_anchors.py.
_FILES = {"ob": "ob_log_anchors.json", "tt": "tt_log_anchors.json"}
_WORDS = re.compile(r"[a-z_]+")
_counts: dict = {}


def load_anchors(system: str) -> list:
    return json.loads((graphs.HERE / _FILES[system]).read_text())["anchors"]


def normal(text: str) -> str:
    return " ".join(_WORDS.findall(text.lower()))


def anchor_counts(view, anchors) -> list:
    """Per anchor: (lines before, lines after) in the caller's log. Cached per window."""
    key = (view.dataset, view.cid, view.shift)
    if key not in _counts:
        _counts.clear()
        logs = view.logs(view.pre[0], view.post[1])
        result = [(0, 0)] * len(anchors)
        by_caller = {}
        for index, anchor in enumerate(anchors):
            by_caller.setdefault(anchor["service"], []).append(index)
        for caller, indexes in by_caller.items():
            own = logs.loc[logs.service == caller] if len(logs) else logs
            if not len(own):
                continue
            late = (own.t >= 0).to_numpy()
            codes, unique = own.message.factorize()
            unique = unique.to_series().reset_index(drop=True)
            if view.system == "ob":
                keyed = unique.map(lambda m: normal(m[:160]))
            for index in indexes:
                if view.system == "ob":
                    hit_unique = keyed.str.startswith(normal(anchors[index]["prefix"])).to_numpy()
                else:
                    hit_unique = unique.str.contains(anchors[index]["prefix"], regex=False).to_numpy()
                hit = hit_unique[codes]
                result[index] = (int((hit & ~late).sum()), int((hit & late).sum()))
        _counts[key] = result
    return _counts[key]


def anchor_scores(view, anchors, targets=None):
    counts = anchor_counts(view, anchors)
    result = {}
    for index, (c_pre, c_post) in enumerate(counts):
        if c_pre + c_post == 0:
            continue
        z = abs(float(signals.poisson_z(c_pre, c_post, view.pre[1] - view.pre[0], view.post[1] - view.post[0])))
        names = targets[index] if targets else anchors[index]["targets"]
        for target in names:
            result[target] = max(result.get(target, 0.0), z / len(names))
    return result


def permuted_targets(anchors, seed, candidates):
    names = sorted(candidates)
    mapping = dict(zip(names, np.random.default_rng(seed).permutation(names)))
    return [[str(mapping.get(t, t)) for t in a["targets"]] for a in anchors]


def text_mention(view):
    logs = view.logs(view.pre[0], view.post[1])
    result = {}
    if not len(logs):
        return result
    lowered = logs.message.str.lower()
    for service in view.candidates:
        stem = service.replace("ts-", "").replace("-service", "").replace("service", "")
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
    anchors = load_anchors(ctx.system)
    variants = {"metric_max_z": lambda v: signals.metric_scores(v),
                "anchor_cpg": lambda v: anchor_scores(v, anchors),
                "text_mention": text_mention,
                "caller_log_graph": lambda v: caller_log_graph(v, static)}
    for seed in (1, 2, 3):
        variants[f"anchor_perm{seed}"] = lambda v, k=seed: anchor_scores(
            v, anchors, permuted_targets(anchors, k, v.candidates))
    return variants, anchors


def build(ctx):
    return rankers(ctx)[0]


def custom(ctx):
    truth = core.load_truth(ctx)
    index, views = core.open_dataset(ctx)
    variants, anchors = rankers(ctx)
    anchored = {t for a in anchors for t in a["targets"]}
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
            "anchors": len(anchors), "anchor_source": _FILES[ctx.system],
            "root_counts": roots, "roots_with_anchor": sorted(anchored & set(roots)),
            "masked": {name: {group: table(values) for group, values in groups.items()} for name, groups in rows.items()}}
