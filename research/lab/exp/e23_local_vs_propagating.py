"""E23 (deep dive after E02/E03): discount only the metrics that propagate.

Finding that started this. On RE3-TT the plain metric score is right in 47% of
cases, resource metrics alone in 100%, and a callee high-pass on a graph in 93%.
So the errors come from latency/error KPIs of services that CALL the faulty one.

Hypothesis. Metric kinds differ in nature. cpu, mem, diskio and socket are local
to a container. latency, error and workload propagate from a callee to its
callers. A dependency graph should discount only the propagating kinds:
    score(s) = max( z_local(s), max(0, z_prop(s) - max_{c in callees(s)} z_prop(c)) )
This needs the graph only, so with a code-derived graph it also runs on RE1,
which has no traces at all.

Variants
  metric_max_z            baseline, no graph
  local_only, prop_only   the two metric families alone (no graph)
  split_<g>               the rule above with graph g
  all_<g>                 the same discount applied to every kind (E02 soft rule)
  split_<g>_rev           discount by callers instead of callees (wrong direction)
  split_<g>_rl1..5        wrong-link controls: service identities permuted
  split_<g>_desc          discount by all descendants, not only direct callees
Graphs g: static (code-derived; all datasets of OB and TT) and trace (pre window).
Support: split_static beats the baseline, the controls do not, on RE3 and
without loss on RE1/RE2. Refutation: the relabel controls give the same gain.
ctx.notes reports, label-free, how often the top service of the baseline is a
direct caller of the top service of the split rule.
"""
from __future__ import annotations

from research.lab import graphs, signals

META = {"id": "e23", "title": "Discount propagating metrics over the code graph",
        "datasets": ["RE1-OB", "RE1-TT", "RE2-OB", "RE2-TT", "RE3-OB", "RE3-TT"], "baseline": "metric_max_z"}

LOCAL = ["cpu", "mem", "diskio", "socket"]
PROP = ["latency-50", "latency-90", "error", "workload"]
_cache: dict = {}


def tables(view):
    key = (view.dataset, view.cid, view.shift)
    if key not in _cache:
        _cache.clear()
        table = signals.metric_table(view).dropna(subset=["z"])
        _cache[key] = {
            "all": table.groupby("service")["z"].max().to_dict(),
            "local": table.loc[table.kind.isin(LOCAL)].groupby("service")["z"].max().to_dict(),
            "prop": table.loc[table.kind.isin(PROP)].groupby("service")["z"].max().to_dict(),
        }
    return _cache[key]


def discount(scores: dict, graph: dict, deep: bool = False) -> dict:
    result = {}
    for service, value in scores.items():
        callees = graphs.descendants(graph, service) if deep else graph.get(service, {})
        explained = max((scores.get(callee, 0.0) for callee in callees if callee != service), default=0.0)
        result[service] = max(0.0, value - explained)
    return result


def split_rule(view, graph, deep=False):
    t = tables(view)
    residual = discount(t["prop"], graph, deep)
    names = set(t["local"]) | set(residual)
    # A tiny share of the raw score keeps the baseline order among fully explained services.
    return {name: max(t["local"].get(name, 0.0), residual.get(name, 0.0)) + 1e-6 * t["all"].get(name, 0.0)
            for name in names}


def all_rule(view, graph):
    t = tables(view)
    residual = discount(t["all"], graph)
    return {name: residual[name] + 1e-6 * t["all"][name] for name in residual}


def build(ctx):
    variants = {"metric_max_z": lambda v: tables(v)["all"],
                "local_only": lambda v: tables(v)["local"],
                "prop_only": lambda v: tables(v)["prop"]}
    static = graphs.static_graph(ctx.system)
    sources = {}
    if static:
        sources["static"] = lambda v: static
    if ctx.has_traces:
        sources["trace"] = lambda v: graphs.trace_graph(v)
    for name, source in sources.items():
        variants[f"split_{name}"] = lambda v, s=source: split_rule(v, s(v))
        variants[f"split_{name}_desc"] = lambda v, s=source: split_rule(v, s(v), deep=True)
        variants[f"all_{name}"] = lambda v, s=source: all_rule(v, s(v))
        variants[f"split_{name}_rev"] = lambda v, s=source: split_rule(v, graphs.reverse(s(v)))
        for seed in range(1, 6):
            variants[f"split_{name}_rl{seed}"] = lambda v, s=source, k=seed: split_rule(
                v, graphs.relabel(s(v), v.candidates, k))
    if static:
        stats = ctx.notes.setdefault("baseline_top_is_caller_of_split_top", {"cases": 0, "changed": 0, "caller": 0})

        def probe(v):
            scores = split_rule(v, static)
            if v.shift == 0 and scores:
                base = tables(v)["all"]
                top_base = max(base, key=lambda n: (base[n], n))
                top_split = max(scores, key=lambda n: (scores[n], n))
                stats["cases"] += 1
                stats["changed"] += int(top_base != top_split)
                stats["caller"] += int(top_base != top_split and top_split in static.get(top_base, {}))
            return scores
        variants["split_static"] = probe
    return variants
