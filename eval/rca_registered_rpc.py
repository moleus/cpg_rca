"""Resolve typed gRPC client calls against server registrations in saved Joern FLOW."""
from collections import defaultdict
import json
import re

# These are generated gRPC API shapes; the captured identifier comes from the program.
GO = re.compile(r"(?:^|[./])Register([A-Za-z_]\w*)Server$")
PYTHON = re.compile(r"(?:^|[.:])add_([A-Za-z_]\w*)Servicer_to_server$")
NODE = re.compile(r"^[\w$.]+\.addService\(\s*(?:[\w$]+\.)*([A-Za-z_$][\w$]*)\.service\s*,")
CLIENT = re.compile(r"(?:^|[./$])([A-Z]\w*?)(?:Client|BlockingStub|FutureStub|Stub)"
                    r"\.([A-Za-z_]\w*)(?::[^()]*(?:\([^()]*\))?)?$")


def registrations(root):
    """Keep one physical witness per contract/provider. Multiple providers stay ambiguous."""
    found = defaultdict(dict)
    for path in sorted(root.glob("*/*.flow.json")):
        flow = json.loads(path.read_bytes())
        for method, graph in flow["methods"].items():
            for node in graph["nodes"]:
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
    return dict(found)


def resolve(name, registry):
    match = CLIENT.search(name)
    if not match:
        return None
    providers = registry.get(match[1], {})
    if len(providers) != 1:
        return None
    return next(iter(providers.items()))
