"""Measure the checkout's production extractor against an executable control."""
from types import SimpleNamespace

from src.offline.finite_state_machine import LogFlowExtractor
from src.offline.flow import SemanticUnitKind
from test_call_context import execute_control, fixture
from call_context import explore


def main():
    flow = fixture()
    graphs = {}
    for method, g in flow["methods"].items():
        units = {u["node_id"]: SimpleNamespace(**dict(u, kind=SemanticUnitKind(u["kind"])))
                 for u in g["nodes"]}
        edges = [SimpleNamespace(**edge) for edge in g["edges"]]
        graphs[method] = SimpleNamespace(**dict(g, nodes=units, edge_list=edges))
    catalog = [SimpleNamespace(call_node_id=key, static_count=1, raw_template=key,
                               method_node_id="child" if key == "X" else "root") for key in "ABDX"]
    model = LogFlowExtractor(catalog).extract(SimpleNamespace(**flow, semantic_graphs=graphs))
    for sequence in [execute_control(), "AXD"]:
        states = model.start_states
        for key in sequence:
            states = {e.target_segment_id for e in model.transitions
                      if e.source_segment_id in states and e.log_call_node_id == key}
        accepted = any(model.states[state].kind == "RETURN_SEGMENT" for state in states)
        print(f"{sequence}: executable={sequence == execute_control()}, upstream={accepted}, "
              f"stack={explore(flow, 'ABDX', sequence)[0]}")
        if sequence == execute_control() and not accepted:
            raise AssertionError("upstream lost the executed control path")


if __name__ == "__main__":
    main()
