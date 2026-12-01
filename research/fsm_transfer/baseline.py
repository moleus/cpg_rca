"""Replay the pinned upstream extractor on JSON; substitute only type imports."""
import ast
import hashlib
from enum import StrEnum
from pathlib import Path
from types import SimpleNamespace


class Kind(StrEnum):
    RETURN = "return"


def load_extractor(path):
    source = Path(path).read_bytes()
    if hashlib.sha256(source).hexdigest() != "eeff763925ec5d111687e4b16144148d247a45d60539f4acb886b74acaf8ae9f":
        raise ValueError("use finite_state_machine.py from ch4t5ky/cpg_rca at a8b8ab1e")
    tree = ast.parse(source)
    substitute = {"src.offline.flow", "src.offline.log"}
    tree.body = [node for node in tree.body if not (isinstance(node, ast.ImportFrom)
                                                     and node.module in substitute)]
    ns = dict(EntrypointFlowResult=SimpleNamespace, SemanticFlowGraph=SimpleNamespace,
              SemanticUnit=SimpleNamespace, SemanticUnitKind=Kind, LogTemplateWithMethod=SimpleNamespace)
    exec(compile(tree, str(path), "exec"), ns)
    return ns["LogFlowExtractor"]


def build(extractor, flow, catalog):
    graphs = {}
    for method, graph in flow["methods"].items():
        units = {unit["node_id"]: SimpleNamespace(**dict(unit, kind=Kind.RETURN
                 if unit["kind"] == "return" else unit["kind"])) for unit in graph["nodes"]}
        edges = [SimpleNamespace(**edge) for edge in graph["edges"]]
        graphs[method] = SimpleNamespace(**dict(graph, nodes=units, edge_list=edges))
    return extractor(SimpleNamespace(**t) for t in catalog).extract(
        SimpleNamespace(**flow, semantic_graphs=graphs))


def accepts(fsm, sequence):
    reachable = fsm.start_states
    for marker in sequence:
        reachable = {edge.target_segment_id for edge in fsm.transitions
                     if edge.source_segment_id in reachable and edge.log_call_node_id == marker}
    return bool(reachable & {key for key, state in fsm.states.items() if state.kind == "RETURN_SEGMENT"})
