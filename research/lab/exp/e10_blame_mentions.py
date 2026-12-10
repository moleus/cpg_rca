"""E10 Blame mentions: does a log line of one service name the service that fails?

Question
    A caller often logs the failure of its callee: "failed to send email",
    "connection refused to paymentservice:50051". Does a cheap text signal (a
    service name inside an error line whose template is new or increased) point to
    the faulty callee, and is it as useful as a code-derived log -> RPC link?
    (This module uses text only; no code link is built here.)

Hypothesis
    The faulty service is named in the error lines of its callers more often than a
    healthy service is. A service that itself blames others is a victim, not a root.

Blame graph (per case, label-free)
    A blames B when a post-window message of A (a) matches signals.ERROR_WORDS, (b) belongs
    to a template (signals.template) whose rate is new or increased against the pre
    window (poisson z >= 3, pre = [-300, 0), post = [0, 180)), and (c) mentions B.
    Mention of B: the candidate name, or its stem (suffix "service" / "-service", prefix
    "ts-" removed; stem length >= 4), case-insensitive, with word boundaries, for example
    "email", "payment", "route", "auth"; host forms such as "emailservice:5000" match too.
    Names must not be followed by "-<letter>" (so "frontend" does not match
    "frontend-external"). Self-mentions are ignored. Mentions are searched in the message
    body: for Spring Boot lines (TT) the timestamp, level, thread and logger class are
    removed first, so the emitter's own logger class is not read as a mention. The error
    keyword test uses the full message.

Variants
    log_template_z        baseline: signals.log_scores(view)
    metric_max_z          reference
    blamed_in             score(B) = sum of z of blaming templates (of other services)
                          that mention B
    blamed_in_count       same with weight 1 per blaming template (no z)
    own_plus_blamed       rrf of log_template_z and blamed_in (services with 0 blame stay
                          absent from the blame channel)
    blamer_out_penalty    log_template_z(A) minus the sum of z of A's own blaming
                          templates (A that blames others is less likely the root)
    mentions_any_line     score(B) = number of error templates of other services that
                          mention B in the post window, NO increase filter (control for
                          constant chatter)
    mentions_any_line_z   same, weight |z| of the template (no filter on z)
    blamed_in_perm_s{1,2,3}        NEGATIVE CONTROL: blamed_in with targets permuted among
                          the candidates (fixed seeds)
    own_plus_blamed_perm_s{1,2,3}  NEGATIVE CONTROL for the fusion

Notes written to ctx.notes (label free): "blame_stats" with, for the fault window and for
the control window, the number of cases seen, the cases with at least one blame edge,
and the mean number of distinct (A, B) edges per case.

Support / refutation
    Support: blamed_in or own_plus_blamed beats log_template_z with a paired delta CI above
    0, the permuted controls fall clearly below, and mentions_any_line is worse than
    blamed_in (the increase filter matters). Refutation: the controls equal the real
    variants (generic words such as "route" or "order" in TT text make the signal
    random), or few cases have any edge.
"""
from __future__ import annotations

import re

import numpy as np
import pandas as pd

from research.lab import signals

META = {"id": "e10", "title": "Blame mentions: service names inside error log lines",
        "datasets": ["RE2-OB", "RE3-OB", "RE2-TT", "RE3-TT", "RE2-SS", "RE3-SS"],
        "baseline": "log_template_z"}

PRE_LEN, POST_LEN = 300.0, 180.0
Z_MIN = 3.0
SEEDS = (1, 2, 3)
_SPRING = re.compile(r"^.*? --- \[[^\]]*\]\s+\S+\s*:\s?", re.S)


def _body(message: str) -> str:
    text = message[:1000]
    match = _SPRING.match(text)
    if match:
        return text[match.end():]
    return signals._MASKS[0][0].sub("", text)


def _stem(name: str) -> str | None:
    stem = name
    if stem.startswith("ts-"):
        stem = stem[3:]
    for suffix in ("-service", "service"):
        if stem.endswith(suffix) and len(stem) > len(suffix):
            stem = stem[:-len(suffix)]
            break
    return stem if len(stem) >= 4 else None


class _Mentions:
    """Candidate name detection with a memo per message body."""

    def __init__(self, candidates):
        self.patterns = {}
        for name in candidates:
            parts = {re.escape(name.lower())}
            stem = _stem(name.lower())
            if stem:
                parts.add(re.escape(stem))
            alias = "|".join(sorted(parts, key=len, reverse=True))
            self.patterns[name] = (
                [p.replace("\\", "") for p in parts],
                re.compile(r"(?<![a-z0-9_])(?:ts-)?(?:" + alias + r")(?:-?service)?(?![a-z0-9_]|-[a-z])"))
        self.memo: dict = {}

    def find(self, body: str) -> tuple:
        if body not in self.memo:
            if len(self.memo) > 200000:
                self.memo.clear()
            low = body.lower()
            self.memo[body] = tuple(sorted(
                name for name, (aliases, pattern) in self.patterns.items()
                if any(a in low for a in aliases) and pattern.search(low)))
        return self.memo[body]


def _case(view, mentions: _Mentions) -> dict:
    logs = view.logs(-PRE_LEN, POST_LEN)
    empty = {"blame": {}, "count": {}, "any_count": {}, "any_z": {}, "out": {}, "edges": 0}
    if logs.empty:
        return empty
    keyed = logs.assign(early=logs.t < 0, late=logs.t >= 0)
    pairs = keyed.groupby(["service", "message"]).agg(c_pre=("early", "sum"), c_post=("late", "sum")).reset_index()
    unique = pd.Series(pairs.message.unique())
    mapping = dict(zip(unique, unique.map(signals.template)))
    pairs["key"] = pairs.message.map(mapping)
    templates = pairs.groupby(["service", "key"])[["c_pre", "c_post"]].sum().reset_index()
    templates["z"] = signals.poisson_z(templates.c_pre.to_numpy(float), templates.c_post.to_numpy(float),
                                       PRE_LEN, POST_LEN)
    z_of = {(s, k): z for s, k, z in zip(templates.service, templates.key, templates.z)}
    post = pairs.loc[pairs.c_post > 0]
    found: dict = {}
    for service, key, message in zip(post.service, post.key, post.message):
        if not signals.ERROR_WORDS.search(message[:1000]):
            continue
        for target in mentions.find(_body(message)):
            if target != service:
                found.setdefault((service, key), set()).add(target)
    blame: dict = {}
    count: dict = {}
    any_count: dict = {}
    any_z: dict = {}
    out: dict = {}
    edges = set()
    for (service, key), targets in found.items():
        z = float(z_of[(service, key)])
        for target in targets:
            any_count[target] = any_count.get(target, 0.0) + 1.0
            any_z[target] = any_z.get(target, 0.0) + abs(z)
        if z >= Z_MIN:
            out[service] = out.get(service, 0.0) + z
            for target in targets:
                blame[target] = blame.get(target, 0.0) + z
                count[target] = count.get(target, 0.0) + 1.0
                edges.add((service, target))
    return {"blame": blame, "count": count, "any_count": any_count, "any_z": any_z, "out": out,
            "edges": len(edges)}


def _permute(scores: dict, candidates, seed: int) -> dict:
    names = sorted(candidates)
    shuffled = list(np.random.default_rng(seed).permutation(names))
    mapping = dict(zip(names, shuffled))
    return {mapping.get(name, name): value for name, value in scores.items()}


def build(ctx):
    if not ctx.has_logs:
        return {}
    mentions = _Mentions(ctx.candidates)
    cache: dict = {}
    base_cache: dict = {}
    stats = {"fault_window": {"cases": 0, "cases_with_edge": 0, "edges": 0},
             "control_window": {"cases": 0, "cases_with_edge": 0, "edges": 0}}
    ctx.notes["blame_stats"] = stats
    ctx.notes["blame_stats_unit"] = "edges are distinct (blamer, blamed) service pairs per case; label free"

    def case(view):
        key = (view.cid, view.shift)
        if key not in cache:
            if len(cache) > 8:
                cache.clear()
            cache[key] = _case(view, mentions)
            row = stats["fault_window" if view.shift == 0 else "control_window"]
            row["cases"] += 1
            row["edges"] += cache[key]["edges"]
            row["cases_with_edge"] += int(cache[key]["edges"] > 0)
            row["mean_edges_per_case"] = round(row["edges"] / row["cases"], 3)
        return cache[key]

    def base(view):
        key = (view.cid, view.shift)
        if key not in base_cache:
            if len(base_cache) > 8:
                base_cache.clear()
            base_cache[key] = signals.log_scores(view)
        return base_cache[key]

    def full(scores, view):
        return {name: float(scores.get(name, 0.0)) for name in view.candidates}

    def fused(view, blamed):
        channel = {k: v for k, v in blamed.items() if v > 0}
        return signals.rrf([base(view), channel], view.candidates)

    def penalty(view):
        out = case(view)["out"]
        return {name: value - out.get(name, 0.0) for name, value in base(view).items()}

    variants = {
        "log_template_z": base,
        "metric_max_z": lambda v: signals.metric_scores(v),
        "blamed_in": lambda v: full(case(v)["blame"], v),
        "blamed_in_count": lambda v: full(case(v)["count"], v),
        "own_plus_blamed": lambda v: fused(v, case(v)["blame"]),
        "blamer_out_penalty": penalty,
        "mentions_any_line": lambda v: full(case(v)["any_count"], v),
        "mentions_any_line_z": lambda v: full(case(v)["any_z"], v),
    }
    for seed in SEEDS:
        variants[f"blamed_in_perm_s{seed}"] = (
            lambda v, s=seed: full(_permute(case(v)["blame"], v.candidates, s), v))
        variants[f"own_plus_blamed_perm_s{seed}"] = (
            lambda v, s=seed: fused(v, _permute(case(v)["blame"], v.candidates, s)))
    return variants
