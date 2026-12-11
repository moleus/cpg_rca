"""Round-2 localization methods for hidden faults. Inputs: healthy and faulty logs
with request ids, the source code and static graphs (astgraph.CodeGraph). Never labels.

Symptom of a deviating request (paired mode): the first index i where the
faulty log sequence differs from the healthy run of the same request; `dev` =
log statement lines that can print the faulty event i and the healthy event i
(a changed, an extra or a missing log), `last` = lines of event i-1 (the last
agreeing one). Unpaired mode: i = the first template or template bigram that
never occurs in the healthy runs of OTHER requests (localize.unpaired_anomaly);
`dev` from the faulty event i only. If `dev` is empty (for example the request
aborted), the anchors are the `last` lines. Requests with the same
(last, dev, observed functions) form a group; a method orders ALL statement
lines per group, and groups are fused by reciprocal rank (k = 10) weighted by
the number of requests, as in round 1. Every method returns a total order:
lines the method does not reach follow in P_near order.

- P_near      primitive: functions of the anchors first, then all other
              lines; inside, by line distance to the nearest anchor.
- G_call      backward walk on the call graph from the anchor function: to
              callers (anchor = the call site) and to callees called at or
              before the anchor line, recursively; functions by walk distance;
              functions that always log (a log at the top level of the body) but
              were not seen in the request's logs go last among the reached ones.
              Inside a function: from the anchor line upwards, then downwards; a
              callee entered from above: return lines first, then bottom-up.
- G_data      backward slice on the dependence graph from the deviating log
              statements and the branch headers that guard them (edge family
              data+call by default: def-use of locals, fields, dict keys, module
              constants, parameters, return values); by slice distance.
- G_path      region between the last agreeing and the deviating log sites on
              the interprocedural CFG (supergraph chop; by distance to the
              deviating site), then the G_data slice of the deviating guards.
- G_spec      spectrum over requests without coverage: Ochiai of log sites and
              of consecutive log-site pairs (failing = the request deviates),
              propagated to code: a site scores its line, a pair scores the
              supergraph chop between the two sites.
- F_graph     reciprocal-rank fusion of G_call, G_data, G_path (F_graph_spec
              adds G_spec, F_graph_text adds round-1 M1s_text_seq).
- D_indeg / D_writer  degree-only controls (no edge is walked): lines of the
              anchor functions first, then all lines by in-degree in the dependence
              graph (number of statements that may read the line's value), or
              writers of shared state (attribute or dict-key writes) first; ties in
              P_near order. D_indeg_g / D_writer_g: the same without the anchor step.
- `_uv`      unpaired mode with the value-aware detector (unpaired_anomaly_v).
Controls: `_rw<seed>` = same algorithm on a degree-preserving rewired graph;
`_rwS<seed>` = only the shared-state edges (field, key) rewired: every writer keeps
its number of readers, the reader-writer pairing is destroyed;
`_rs<seed>` = the symptom replaced by a random log site (G_spec: the failing
request set replaced by a random set of the same size).
"""

from __future__ import annotations

import ast
import hashlib
import math
import random
import re
from collections import Counter
from dataclasses import dataclass

from research.lab.mutation.astgraph import bfs
from research.lab.mutation.localize import (_interval_region, first_divergence, mask, message_of, sequences,
                                            unpaired_anomaly)
from research.lab.mutation.localize import rrf as text_rrf

RRF_K = 10
UNSEEN_PENALTY = 100


@dataclass(frozen=True)
class Group:
    last: tuple
    dev: tuple
    observed: frozenset

    @property
    def anchors(self) -> tuple:
        return self.dev or self.last


def _sites_of(graph, events) -> tuple:
    out = []
    for event in events:
        out.extend(graph.sites(message_of(event)))
    return tuple(sorted(set(out)))


def _observed(graph, events) -> frozenset:
    return frozenset(graph.log_sites[s]["function"] for s in _sites_of(graph, events))


def paired_groups(healthy, faulty, graph) -> Counter:
    groups: Counter = Counter()
    hs, fs = sequences(healthy), sequences(faulty)
    for rid in sorted(set(hs) | set(fs)):
        h, f = hs.get(rid, []), fs.get(rid, [])
        i = first_divergence(h, f)
        if i is None:
            continue
        last = _sites_of(graph, [h[i - 1]]) if i > 0 else ()
        dev = _sites_of(graph, [seq[i] for seq in (f, h) if i < len(seq)])
        if last or dev:
            groups[Group(last, dev, _observed(graph, h + f[:i + 1]))] += 1
    return groups


def paired_failing(healthy, faulty) -> set:
    hs, fs = sequences(healthy), sequences(faulty)
    return {rid for rid in set(hs) | set(fs) if hs.get(rid, []) != fs.get(rid, [])}


def unpaired_groups(healthy, faulty, graph, detector=None) -> tuple[Counter, set]:
    detector = detector or unpaired_anomaly
    groups: Counter = Counter()
    flagged = set()
    for rid, events in sorted(sequences(faulty).items()):
        i = detector(healthy, rid, events)
        if i is None:
            continue
        flagged.add(rid)
        last = _sites_of(graph, [events[i - 1]]) if i > 0 else ()
        dev = _sites_of(graph, [events[i]]) if i < len(events) else ()
        if last or dev:
            groups[Group(last, dev, _observed(graph, events))] += 1
    return groups, flagged


NUMBER = re.compile(r"-?\d+")
CATEGORICAL = 5  # a numeric field with at most this many distinct reference values is treated as a category
_VALUES: dict = {}


def _value_reference(healthy) -> dict:
    """(masked template, field index) -> {"count": Counter(value -> number of requests), "low": [...], "high": [...]}."""
    key = id(healthy)
    if key in _VALUES:
        return _VALUES[key]
    per: dict = {}
    for rid, events in sequences(healthy).items():
        for event in events:
            message = message_of(event)
            template = mask(message)
            for index, value in enumerate(int(x) for x in NUMBER.findall(message)):
                per.setdefault((template, index), {}).setdefault(rid, set()).add(value)
    reference = {}
    for field, by_rid in per.items():
        count = Counter(v for values in by_rid.values() for v in values)
        lows = sorted((min(values), rid) for rid, values in by_rid.items())[:2]
        highs = sorted(((max(values), rid) for rid, values in by_rid.items()), reverse=True)[:2]
        reference[field] = {"count": count, "own": by_rid, "low": lows, "high": highs}
    _VALUES.clear()
    _VALUES[key] = reference
    return reference


def value_anomaly(reference: dict, rid: str, message: str) -> bool:
    """A numeric field outside the healthy reference of OTHER requests (leave the request out).

    Category (<= CATEGORICAL distinct reference values): a value no other request printed.
    Otherwise: a value below the minimum or above the maximum of the other requests.
    """
    template = mask(message)
    for index, value in enumerate(int(x) for x in NUMBER.findall(message)):
        ref = reference.get((template, index))
        if ref is None:
            continue
        own = ref["own"].get(rid, set())
        others = {v for v, n in ref["count"].items() if n - (v in own) > 0}
        if not others:
            continue
        if len(others) <= CATEGORICAL:
            if value not in others:
                return True
            continue
        low = next((v for v, r in ref["low"] if r != rid), None)
        high = next((v for v, r in ref["high"] if r != rid), None)
        if (low is not None and value < low) or (high is not None and value > high):
            return True
    return False


def unpaired_anomaly_v(healthy, rid: str, events: list):
    """Value-aware unpaired detector: the round-1 template/bigram rule, or an earlier numeric outlier."""
    first = unpaired_anomaly(healthy, rid, events)
    reference = _value_reference(healthy)
    limit = first if first is not None else len(events)
    for i in range(min(limit, len(events))):
        if value_anomaly(reference, rid, message_of(events[i])):
            return i
    return first


def text_unpaired_v(healthy, faulty, index) -> dict:
    """Round-1 M1u (line interval between grep sites), anomaly position from unpaired_anomaly_v."""
    groups: Counter = Counter()
    for rid, events in sequences(faulty).items():
        i = unpaired_anomaly_v(healthy, rid, events)
        if i is None:
            continue
        last = tuple(index.sites(message_of(events[i - 1]))) if i > 0 else ()
        targets = tuple(index.sites(message_of(events[i]))) if i < len(events) else ()
        if last or targets:
            groups[(last, targets)] += 1
    return text_rrf([(n, _interval_region(index, last, targets)) for (last, targets), n in groups.items()])


def false_alarms(healthy, detector) -> int:
    return sum(detector(healthy, rid, events) is not None for rid, events in sequences(healthy).items())


def rrf(ranked_lists) -> dict:
    scores: dict = {}
    for weight, ranked in ranked_lists:
        for position, line in enumerate(ranked):
            scores[line] = scores.get(line, 0.0) + weight / (RRF_K + position)
    return scores


def order_of(scores: dict) -> list:
    return [line for line, _ in sorted(scores.items(), key=lambda item: (-item[1], item[0]))]


class Ranker:
    """Per-group orderings on one graph (original or rewired). Results are cached."""

    def __init__(self, graph, family: str = "data+call"):
        self.graph = graph
        self.family = family
        self.universe = graph.universe
        self.function_of = graph.function_of
        self.cache: dict = {}

    # ── primitive ───────────────────────────────────────────────────────────

    def near(self, anchors: tuple) -> list:
        key = ("near", anchors)
        if key not in self.cache:
            fns = {self.function_of[a] for a in anchors if a in self.function_of}
            self.cache[key] = sorted(self.universe, key=lambda line: (
                self.function_of[line] not in fns, min((abs(line - a) for a in anchors), default=0), line))
        return self.cache[key]

    def degree_order(self, anchors: tuple, kind: str, anchored: bool) -> list:
        """Degree-only control: no edge is walked. kind 'indeg' or 'writer'."""
        key = ("degree", anchors, kind, anchored)
        if key not in self.cache:
            if not hasattr(self, "_indeg"):
                self._indeg = self.graph.in_degree(self.family)
                self._writers = self.graph.shared_writers()
            fns = {self.function_of[a] for a in anchors if a in self.function_of} if anchored else set()
            near_pos = {line: i for i, line in enumerate(self.near(anchors))}
            prior = (lambda l: -self._indeg.get(l, 0)) if kind == "indeg" else (lambda l: l not in self._writers)
            self.cache[key] = sorted(self.universe, key=lambda l: (
                bool(fns) and self.function_of[l] not in fns, prior(l), near_pos[l]))
        return self.cache[key]

    def _complete(self, ranked: list, anchors: tuple) -> list:
        seen = set(ranked)
        return ranked + [line for line in self.near(anchors) if line not in seen]

    # ── call-graph walk ─────────────────────────────────────────────────────

    def call_walk(self, group: Group) -> list:
        key = ("call", group)
        if key in self.cache:
            return self.cache[key]
        g = self.graph
        anchors = group.anchors
        start = [(self.function_of[a], a) for a in anchors if a in self.function_of]
        dist: dict = {}
        best_anchor: dict = {}
        frontier = list(dict.fromkeys(start))
        depth = 0
        seen_states = set(frontier)
        while frontier:
            nxt = []
            for fn, anchor in frontier:
                if fn not in dist:
                    dist[fn] = depth
                    best_anchor[fn] = anchor
                for caller, line in g.callers.get(fn, ()):
                    state = (caller, line)
                    if state not in seen_states:
                        seen_states.add(state)
                        nxt.append(state)
                for callee, line in g.callees.get(fn, ()):
                    if anchor is None or line <= anchor:
                        state = (callee, None)
                        if state not in seen_states:
                            seen_states.add(state)
                            nxt.append(state)
            frontier = nxt
            depth += 1
        order = sorted(dist, key=lambda fn: (
            dist[fn] + (UNSEEN_PENALTY if fn in g.must_log and fn not in group.observed else 0),
            g.def_line.get(fn, 0)))
        ranked = []
        for fn in order:
            lines = g.lines_of.get(fn, [])
            anchor = best_anchor[fn]
            if anchor is not None:
                above = sorted((l for l in lines if l <= anchor), reverse=True)
                below = sorted(l for l in lines if l > anchor)
                ranked += above + below
            else:
                returns = sorted((l for l in lines if isinstance(g.stmt_nodes.get(l), ast.Return)), reverse=True)
                rest = sorted(set(lines) - set(returns), reverse=True)
                ranked += returns + rest
        result = self._complete(ranked, anchors)
        self.cache[key] = result
        return result

    # ── dependence slice ────────────────────────────────────────────────────

    def slice_from(self, seeds: tuple, anchors: tuple, family: str | None = None) -> list:
        family = family or self.family
        key = ("slice", seeds, anchors, family)
        if key in self.cache:
            return self.cache[key]
        dist = bfs(self.graph.dep_adjacency(family), list(seeds))
        near_pos = {line: i for i, line in enumerate(self.near(anchors))}
        ranked = sorted((l for l in dist if l in near_pos), key=lambda l: (dist[l], near_pos[l]))
        self.cache[key] = ranked
        return ranked

    def guard_seeds(self, sites: tuple) -> tuple:
        seeds = set(sites)
        for site in sites:
            seeds.update(self.graph.guards.get(site, ()))
        return tuple(sorted(seeds))

    def data_slice(self, group: Group, family: str | None = None) -> list:
        anchors = group.anchors
        key = ("data", group.anchors, family or self.family)
        if key not in self.cache:
            ranked = self.slice_from(self.guard_seeds(anchors), anchors, family)
            self.cache[key] = self._complete(ranked, anchors)
        return self.cache[key]

    # ── path difference ─────────────────────────────────────────────────────

    def path_diff(self, group: Group) -> list:
        key = ("path", group.last, group.dev)
        if key in self.cache:
            return self.cache[key]
        anchors = group.anchors
        region = self.graph.chop(group.last, group.dev)
        guards = tuple(sorted({g for site in group.dev for g in self.graph.guards.get(site, ())}))
        extra = self.slice_from(guards, anchors) if guards else []
        ranked = list(dict.fromkeys(region + extra + list(group.dev) + list(group.last)))
        result = self._complete(ranked, anchors)
        self.cache[key] = result
        return result


def group_key(item) -> tuple:
    group = item[0]
    return (group.last, group.dev, tuple(sorted(group.observed)))


def aggregate(groups: Counter, per_group) -> dict:
    return rrf([(count, per_group(group)) for group, count in sorted(groups.items(), key=group_key)])


def spectrum(ranker: Ranker, faulty, failing: set) -> dict:
    """Ochiai of log sites and consecutive site pairs over requests; propagated to code by the graph."""
    graph = ranker.graph
    elements_of: dict = {}
    for rid, events in sequences(faulty).items():
        sites = [graph.sites(message_of(e)) for e in events]
        items = set()
        for current in sites:
            if current:
                items.add(("site", current))
        for a, b in zip(sites, sites[1:]):
            if a and b:
                items.add(("pair", a, b))
        elements_of[rid] = items
    total_failed = len(failing)
    if not total_failed:
        return {}
    ef, ep = Counter(), Counter()
    for rid, items in elements_of.items():
        for item in items:
            (ef if rid in failing else ep)[item] += 1
    suspicious = {}
    for item in set(ef) | set(ep):
        denominator = math.sqrt(total_failed * (ef[item] + ep[item]))
        if ef[item] and denominator:
            suspicious[item] = ef[item] / denominator
    best: dict = {}
    for item, value in suspicious.items():
        if item[0] == "site":
            lines = list(item[1])
        else:
            lines = ranker.graph.chop(item[1], item[2]) + list(item[2])
        for position, line in enumerate(lines):
            key = (-value, position)
            if line not in best or key < best[line]:
                best[line] = key
    ranked = sorted(best, key=lambda line: (best[line], line))
    top = max(suspicious, key=lambda item: (suspicious[item], repr(item)), default=None)
    anchors = (top[1] if top[0] == "site" else top[2]) if top else ()
    order = ranker._complete(ranked, anchors) if anchors else ranked + [l for l in ranker.universe if l not in best]
    return {line: float(len(order) - i) for i, line in enumerate(order)}


def _seed(*parts) -> int:
    return int(hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest()[:12], 16)


def random_symptom(groups: Counter, graph, mid: str, seed: int) -> Counter:
    """Negative control: the anchors (dev, or last when dev is empty) become one random log site."""
    sites = sorted(graph.active_sites)
    out: Counter = Counter()
    for index, (group, count) in enumerate(sorted(groups.items(), key=group_key)):
        rng = random.Random(_seed(mid, seed, index))
        site = (rng.choice(sites),)
        if group.dev:
            out[Group(group.last, site, group.observed)] += count
        else:
            out[Group(site, (), group.observed)] += count
    return out


def as_scores(order: list) -> dict:
    return {line: float(len(order) - i) for i, line in enumerate(order)}


def graph_methods(prefix: str, ranker: Ranker, groups: Counter, faulty, failing: set,
                  extra_fusion: dict | None = None, spec: bool = True) -> dict:
    """All G_* methods and fusions for one input mode on one graph. Returns {name: line scores}."""
    out = {}
    out[f"G_call{prefix}"] = aggregate(groups, ranker.call_walk)
    out[f"G_data{prefix}"] = aggregate(groups, ranker.data_slice)
    out[f"G_path{prefix}"] = aggregate(groups, ranker.path_diff)
    if spec:
        out[f"G_spec{prefix}"] = spectrum(ranker, faulty, failing)
    parts = [order_of(out[f"G_call{prefix}"]), order_of(out[f"G_data{prefix}"]), order_of(out[f"G_path{prefix}"])]
    out[f"F_graph{prefix}"] = rrf([(1, p) for p in parts])
    if spec:
        out[f"F_graph_spec{prefix}"] = rrf([(1, p) for p in parts + [order_of(out[f"G_spec{prefix}"])]])
    for name, scores in (extra_fusion or {}).items():
        out[f"F_graph_text{prefix}"] = rrf([(1, p) for p in parts + [order_of(scores)]])
    return out


def localize_hidden(mid: str, healthy, faulty, rankers: dict, *, m1s_scores=None, rewire_seeds=(1, 2, 3),
                    symptom_seeds=(1, 2, 3), unpaired: bool = True, family_variants=()) -> dict:
    """rankers: {"orig": Ranker, "rw1": Ranker, "rwS1": Ranker, ...}.

    Returns {method: {"lines": scores, "detected": bool}}.
    """
    base = rankers["orig"]
    graph = base.graph
    results: dict = {}
    groups = paired_groups(healthy, faulty, graph)
    failing = paired_failing(healthy, faulty)
    results["P_near"] = aggregate(groups, lambda g: base.near(g.anchors))
    results.update(graph_methods("", base, groups, faulty, failing,
                                 extra_fusion={"M1s": m1s_scores} if m1s_scores else None))
    for kind in ("indeg", "writer"):
        results[f"D_{kind}"] = aggregate(groups, lambda g, k=kind: base.degree_order(g.anchors, k, True))
        results[f"D_{kind}_g"] = aggregate(groups, lambda g, k=kind: base.degree_order(g.anchors, k, False))
    for family in family_variants:
        results[f"G_data@{family}"] = aggregate(groups, lambda g, f=family: base.data_slice(g, f))
    for seed in rewire_seeds:
        results.update(graph_methods(f"_rw{seed}", rankers[f"rw{seed}"], groups, faulty, failing))
        if f"rwS{seed}" in rankers:
            results.update(graph_methods(f"_rwS{seed}", rankers[f"rwS{seed}"], groups, faulty, failing, spec=False))
        for family in family_variants:
            for prefix in ("rw", "rwS"):
                ranker = rankers.get(f"{prefix}{seed}")
                if ranker is not None:
                    results[f"G_data@{family}_{prefix}{seed}"] = aggregate(
                        groups, lambda g, f=family, r=ranker: r.data_slice(g, f))
    all_rids = sorted(set(sequences(faulty)) | set(sequences(healthy)))
    for seed in symptom_seeds:
        fake = random_symptom(groups, graph, mid, seed)
        results[f"P_near_rs{seed}"] = aggregate(fake, lambda g: base.near(g.anchors))
        rng = random.Random(_seed(mid, "failing", seed))
        fake_failing = set(rng.sample(all_rids, min(len(failing), len(all_rids))))
        results.update(graph_methods(f"_rs{seed}", base, fake, faulty, fake_failing))
    if unpaired:
        ugroups, flagged = unpaired_groups(healthy, faulty, graph)
        results["P_near_u"] = aggregate(ugroups, lambda g: base.near(g.anchors))
        results.update(graph_methods("_u", base, ugroups, faulty, flagged))
        for seed in rewire_seeds:
            results.update(graph_methods(f"_u_rw{seed}", rankers[f"rw{seed}"], ugroups, faulty, flagged))
        vgroups, vflagged = unpaired_groups(healthy, faulty, graph, unpaired_anomaly_v)
        results["P_near_uv"] = aggregate(vgroups, lambda g: base.near(g.anchors))
        results.update(graph_methods("_uv", base, vgroups, faulty, vflagged, spec=False))
        for seed in rewire_seeds:
            results.update(graph_methods(f"_uv_rw{seed}", rankers[f"rw{seed}"], vgroups, faulty, vflagged,
                                         spec=False))
            if f"rwS{seed}" in rankers:
                results.update(graph_methods(f"_uv_rwS{seed}", rankers[f"rwS{seed}"], vgroups, faulty, vflagged,
                                             spec=False))
    return {name: {"lines": scores, "detected": bool(scores)} for name, scores in results.items()}
