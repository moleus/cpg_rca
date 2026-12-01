"""Resolve typed gRPC client calls against server registrations in saved Joern FLOW."""
from collections import defaultdict, deque
import json
import re

from src.online.java_rpc_registration import registry_calls
from src.online.trie_matcher import ServiceTrieMatcher, normalize_text

# These are generated gRPC API shapes; the captured identifier comes from the program.
GO = re.compile(r"(?:^|[./])Register([A-Za-z_]\w*)Server$")
PYTHON = re.compile(r"(?:^|[.:])add_([A-Za-z_]\w*)Servicer_to_server$")
NODE = re.compile(r"^[\w$.]+\.addService\(\s*(?:[\w$]+\.)*([A-Za-z_$][\w$]*)\.service\s*,")
CLIENT = re.compile(r"(?:^|[./$])([A-Z]\w*?)(?:Client|BlockingStub|FutureStub|Stub)"
                    r"\.([A-Za-z_]\w*)(?::[^()]*(?:\([^()]*\))?)?$")


def registrations(root, cpg_root=None):
    """Keep one physical witness per contract/provider. Multiple providers stay ambiguous."""
    found = defaultdict(dict)
    java = defaultdict(dict)
    for path in sorted(root.glob("*/*.flow.json")):
        flow = json.loads(path.read_bytes())
        for method, graph in flow["methods"].items():
            for node in graph["nodes"]:
                if cpg_root is not None and any(".addService:" in n for n in node.get("callee_full_names", ())):
                    java[path.parent.name].setdefault((method, node["node_id"]), (method, node, path.name))
                if node["kind"] != "call":
                    continue
                names = node.get("callee_full_names", ())
                contracts = set()
                for name in names:
                    match = GO.search(name) or PYTHON.search(name)
                    if match:
                        contracts.add(match[1])
                if any("grpc" in n.lower() and n.endswith(":addService") for n in names):
                    match = NODE.match(node["code"])
                    if match:
                        contracts.add(match[1])
                for contract in sorted(contracts):
                    found[contract].setdefault(path.parent.name, {
                        "method": method, "node_id": str(node["node_id"]), "line": node.get("line", ""),
                        "flow": path.name, "contract": contract})
    for service, anchors in java.items():
        dot_path = cpg_root / service / "export.dot"
        if dot_path.is_file():
            try:
                for contract, evidence in registry_calls(dot_path, anchors.values()):
                    found[contract].setdefault(service, evidence)
            except FileNotFoundError as e:
                if e.filename == "gvpr":
                    raise RuntimeError("Java RPC registration evidence requires Graphviz gvpr on PATH") from e
                raise
    return dict(found)


def resolve(name, registry):
    match = CLIENT.search(name)
    if not match:
        return None
    providers = registry.get(match[1], {})
    if len(providers) != 1:
        return None
    return next(iter(providers.items()))


PRINTF = re.compile(r'\.(?:Error|Warn|Info|Debug|Fatal|Panic)f\(\s*"([^"]*?)(?<!%)%(?!%)')


def preceding_calls(logger, method, nodes, predecessors, adjacency, calls):
    """Stop at the closest predecessor layer with a registered RPC (six CFG edges)."""
    seen = {logger}
    frontier = {logger: []}
    for distance in range(1, 7):
        following = {}
        for node, guards in sorted(frontier.items()):
            for previous, branch in sorted(predecessors[node]):
                if previous in seen:
                    continue
                guard = [{"line": nodes[previous].get("line"), "branch": branch,
                          "condition": nodes[previous]["code"]}] if branch else []
                following.setdefault(previous, guard + guards)
        frontier = following
        seen.update(frontier)
        found = []
        for previous, guards in sorted(frontier.items()):
            unit = nodes[previous]
            direct = [r for r in calls[method] if r["rpc"] in unit["callee_full_names"]
                      and (not unit.get("line") or unit["line"] == r["rpc_line"])]
            locations = [(r, 0) for r in direct]
            queue = deque((m, 1) for m in unit["internal_callee_full_names"])
            visited = set()
            while queue:
                callee, hops = queue.popleft()
                if callee in visited:
                    continue
                visited.add(callee)
                locations.extend((r, hops) for r in calls[callee])
                if hops < 3:
                    queue.extend((child, hops + 1) for child in sorted(adjacency.get(callee, ())))
            found.extend(dict(r, method_hops=hops, cfg_distance=distance, guards=guards)
                         for r, hops in locations)
        if found or not frontier:
            return found
    return []


def graph_index(root, cpg_root=None):
    """Index source-backed logger prefixes and nearby typed RPCs, keyed by log service."""
    registry = registrations(root, cpg_root)
    by_token = defaultdict(list)
    edges = set()
    tries = sorted(root.glob("*/trie.json"))
    for trie in tries:
        service = trie.parent.name
        templates = {t["call_node_id"]: t["raw_template"] for t in ServiceTrieMatcher(trie).templates}
        anchors = {}
        for path in sorted(trie.parent.glob("*.flow.json")):
            flow = json.loads(path.read_bytes())
            calls = defaultdict(list)
            for ext in flow["external_calls"]:
                rpc = ext["callee_full_name"]
                resolved = resolve(rpc, registry)
                if resolved and resolved[0] != service:
                    target, proof = resolved
                    edges.add((service, target))
                    calls[ext["caller_full_name"]].append({
                        "target": target, "rpc": rpc, "caller": ext["caller_full_name"],
                        "rpc_line": ext.get("line"), "provider_registration": proof})
            if not calls:
                continue
            methods = flow["methods"]
            adjacency = {name: {c for u in g["nodes"] for c in u["internal_callee_full_names"]}
                         for name, g in methods.items()}
            fsm_logs = None
            fsm_path = path.with_suffix("").with_suffix(".fsm.json")
            if fsm_path.is_file():
                fsm = json.loads(fsm_path.read_bytes())
                if flow.get("entrypoint_node_id") is not None and fsm.get("entrypoint_node_id") == flow["entrypoint_node_id"]:
                    fsm_logs = {str(t["log_call_node_id"]) for t in fsm["transitions"]}
            for name, graph in methods.items():
                nodes = {u["node_id"]: u for u in graph["nodes"]}
                predecessors = defaultdict(set)
                for edge in graph["edges"]:
                    a, b = edge["source_id"], edge["target_id"]
                    if a in nodes and b in nodes:
                        predecessors[b].add((a, edge.get("condition") or ""))
                for key, unit in nodes.items():
                    for call_id in (str(c) for c in unit["call_node_ids"]):
                        if call_id not in templates:
                            continue
                        text = templates[call_id].partition("<*>")[0]
                        formatter = PRINTF.search(unit["code"].replace(r'\"', '"'))
                        prefix = normalize_text(formatter[1] if formatter else text)
                        if len(prefix.split()) < 3:
                            continue
                        for r in preceding_calls(key, name, nodes, predecessors, adjacency, calls):
                            proof = dict(r, call_id=call_id, symptom_service=service, prefix=prefix,
                                         logger_method=name, log_line=unit.get("line"), flow=path.name,
                                         in_saved_fsm=call_id in fsm_logs if fsm_logs is not None else None)
                            candidate = (call_id, r["target"], r["rpc"])
                            cost = (r["cfg_distance"], r["method_hops"], path.name)
                            if candidate not in anchors or cost < anchors[candidate][0]:
                                anchors[candidate] = cost, proof
        sites = defaultdict(list)
        for (call_id, _, _), (_, proof) in sorted(anchors.items()):
            sites[call_id].append(proof)
        for routes in sites.values():
            prefix = routes[0]["prefix"]
            by_token[service, prefix.split()[0]].append((prefix, routes))
    details = {"service_catalogs": len(tries), "caller_provider_pairs": len(edges),
               "registered_contracts": sum(len(owners) == 1 for owners in registry.values()),
               "ambiguous_contracts": sorted(k for k, owned in registry.items() if len(owned) > 1),
               "logger_sites": sum(map(len, by_token.values()))}
    return by_token, details


def match_sites(index, service, message):
    text = normalize_text(message.partition("\n")[0])
    if not text:
        return []
    return [routes for prefix, routes in index.get((service, text.split()[0]), ())
            if text == prefix or text.startswith(prefix + " ")]
