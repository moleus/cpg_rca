"""Project typed RPC relationships from existing FLOW/trie artifacts."""
import argparse
from collections import defaultdict, deque
from functools import lru_cache
import json
from pathlib import Path
import re

from src.online.trie_matcher import normalize_text
from eval.rca_rank import ERROR, FRAME
from eval.rca_registered_rpc import resolve

RPC = re.compile(r"(?:[./])([A-Z]\w*?Service)(?:Client|Stub)\.([A-Za-z]\w*)$")
PRINTF_LOG = re.compile(r'\.(?:Error|Warn|Info|Debug|Fatal|Panic)f\(\s*"([^"]*%)')
FORMAT = re.compile(r"%(?!%)")
MAX_INTERNAL_HOPS = 2
MAX_CFG_HOPS = 6


def shortest(start, adjacency):
    seen = {start: 0}
    queue = deque([start])
    while queue:
        caller = queue.popleft()
        if seen[caller] >= MAX_INTERNAL_HOPS:
            continue
        for callee in adjacency.get(caller, ()):
            if callee not in seen:
                seen[callee] = seen[caller] + 1
                queue.append(callee)
    return seen


def preceding_calls(node_id, nodes, predecessors, adjacency, calls):
    """Stop at the closest RPC-capable predecessor layer, bounded to six CFG edges."""
    frontier = {node_id: []}
    seen = {node_id}
    for distance in range(1, MAX_CFG_HOPS + 1):
        following = {}
        for node, guards in sorted(frontier.items()):
            for prev, branch in sorted(predecessors[node]):
                if prev in seen:
                    continue
                new = [{"line": nodes[prev].get("line", ""),
                        "condition": nodes[prev]["code"], "branch": branch}] if branch else []
                following.setdefault(prev, new + guards)
        frontier = following
        seen.update(frontier)
        routes = []
        for prev, guards in sorted(frontier.items()):
            node = nodes[prev]
            local_names = set(node.get("callee_full_names", ()))
            for caller in node.get("internal_callee_full_names", ()):
                for method, hops in sorted(shortest(caller, adjacency).items()):
                    routes.extend((method, link, hops + 1, distance, node, guards)
                                  for link in calls.get(method, ()))
            for caller, links in calls.items():
                routes.extend((caller, link, 0, distance, node, guards)
                              for link in links if link[1] in local_names)
        if routes:
            return routes
    return []


def project(root, *, registry=None, require_fsm=False):
    directories = {path.parent.name: path for path in sorted(root.glob("*/trie.json"))}
    canonical = {name.casefold(): name for name in directories}
    output = {}
    for service, trie in directories.items():
        anchors = {}
        for template in json.loads(trie.read_text())["templates"]:
            prefix = normalize_text(template["raw_template"].split("<*>")[0])
            anchors[str(template["call_node_id"])] = {
                "prefix": prefix, "method_node_id": str(template["method_node_id"]), "routes": [],
            }
        all_targets = set()
        for artifact in sorted(trie.parent.glob("*.flow.json")):
            flow = json.loads(artifact.read_text())
            calls = defaultdict(list)
            provider_evidence = {}
            for call in flow["external_calls"]:
                name = call["callee_full_name"]
                if registry is None:
                    match = RPC.search(name)
                    target = canonical.get(match[1].casefold()) if match else None
                else:
                    resolved = resolve(name, registry)
                    if not resolved:
                        continue
                    target, provider_evidence[name] = resolved
                if target and target != service:
                    all_targets.add(target)
                    calls[call["caller_full_name"]].append((target, name, call.get("line", "")))
            if not calls:
                continue
            fsm_ids = None
            if registry is not None or require_fsm:
                saved = artifact.with_suffix("").with_suffix(".fsm.json")
                if saved.is_file():
                    fsm = json.loads(saved.read_bytes())
                    if flow.get("entrypoint_node_id") is not None and fsm.get("entrypoint_node_id") == flow["entrypoint_node_id"]:
                        fsm_ids = {str(t["log_call_node_id"]) for t in fsm["transitions"]}
            methods = flow["methods"]
            adjacency = {
                method: {callee for node in body["nodes"]
                         for callee in node.get("internal_callee_full_names", ())}
                for method, body in methods.items()
            }
            entry = flow["entrypoint_full_name"]
            # Index log nodes once per FLOW. A log call can appear under many entrypoints.
            for method, body in methods.items():
                anchored = [(str(call_id), node) for node in body["nodes"]
                            for call_id in node.get("call_node_ids", ())
                            if str(call_id) in anchors]
                if not anchored:
                    continue
                nodes = {str(node["node_id"]): node for node in body["nodes"]}
                predecessors = defaultdict(set)
                for edge in body["edges"]:
                    source, target = str(edge["source_id"]), str(edge["target_id"])
                    if source in nodes and target in nodes:
                        predecessors[target].add((source, edge.get("condition") or ""))
                for call_id, node in anchored:
                    if require_fsm and (fsm_ids is None or call_id not in fsm_ids):
                        continue
                    anchor = anchors[call_id]
                    formatter = PRINTF_LOG.search(node["code"].replace(r'\"', '"'))
                    if formatter:
                        prefix = normalize_text(FORMAT.split(formatter[1], maxsplit=1)[0])
                        if prefix:
                            anchor["prefix"] = prefix
                    for caller, (target, rpc, line), hops, distance, prev, guards in preceding_calls(
                            str(node["node_id"]), nodes, predecessors, adjacency, calls):
                        route = {"target": target, "rpc": rpc, "caller": caller,
                                 "rpc_line": line, "log_line": node.get("line", ""),
                                 "logger_method": method, "method_hops": hops,
                                 "cfg_distance": distance, "preceding_line": prev.get("line", ""),
                                 "guards": guards,
                                 "flow": artifact.name, "entrypoint": entry}
                        if registry is not None:
                            route["provider_registration"] = provider_evidence[rpc]
                            route["in_saved_fsm"] = call_id in fsm_ids if fsm_ids is not None else None
                        anchor["routes"].append(route)
        projected = []
        for call_id, anchor in sorted(anchors.items()):
            # Keep one shortest, deterministic witness per RPC/logger pair.
            unique = {}
            for route in sorted(anchor["routes"], key=lambda r: (r["cfg_distance"], r["method_hops"], r["flow"])):
                unique.setdefault((route["target"], route["rpc"]), route)
            if unique and len(anchor["prefix"].split()) >= 3:
                projected.append({"call_id": call_id, **anchor, "routes": list(unique.values())})
        output[service] = {"targets": sorted(all_targets), "anchors": projected}
    return output


def graph_scores(catalog, before, after):
    """Vote for a potential dependency using a new or increased symptom."""
    counts = defaultdict(lambda: [0, 0])
    service_counts = defaultdict(lambda: [0, 0])
    by_initial = defaultdict(list)
    for service, entry in catalog.items():
        for anchor in entry["anchors"]:
            by_initial[service, anchor["prefix"].split()[0]].append(anchor)

    @lru_cache(maxsize=8192)
    def matches(service, message):
        text = normalize_text(message.partition("\n")[0])
        if not text:
            return []
        return [anchor for anchor in by_initial.get((service, text.split()[0]), ())
                if text == anchor["prefix"] or text.startswith(anchor["prefix"] + " ")]

    witnesses = {}
    for side, observations in enumerate((before, after)):
        for service, message, n in observations:
            if n <= 0 or service not in catalog or not message or not (ERROR.search(message) or FRAME.search(message)):
                continue
            service_counts[service][side] += n
            anchors = matches(service, message)
            for anchor in anchors:
                key = service, anchor["call_id"]
                counts[key][side] += n / len(anchors)
                witnesses[key] = anchor

    flat, scoped = defaultdict(float), defaultdict(float)
    reasons = defaultdict(list)
    for service, (pre, post) in service_counts.items():
        targets = catalog[service]["targets"]
        if targets and post > pre:
            for target in targets:
                flat[target] += (post - pre) / len(targets)
    for (service, call_id), (pre, post) in counts.items():
        if post <= pre:
            continue
        anchor = witnesses[service, call_id]
        targets = {route["target"] for route in anchor["routes"]}
        for target in targets:
            routes = [r for r in anchor["routes"] if r["target"] == target]
            hops = min(r["method_hops"] for r in routes)
            scoped[target] += (post - pre) / (len(targets) * (1 + hops))
            reasons[target].append({"symptom_service": service, "prefix": anchor["prefix"],
                                    "call_id": call_id, "before": pre, "after": post,
                                    "routes": routes,
                                    "semantics": "static RPC candidate; execution and build unverified"})
    return dict(flat), dict(scoped), dict(reasons)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("artifacts", type=Path, help="directory with service subdirectories")
    args = parser.parse_args()
    print(json.dumps(project(args.artifacts), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()

