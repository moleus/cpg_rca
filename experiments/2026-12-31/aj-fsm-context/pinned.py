"""Load unmodified public Python sources in separate processes, one per pin."""
import json
from dataclasses import replace
from itertools import combinations
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from model import DEPTH, Case, cases, cfg, language, reference

PINS = {
    "upstream": "a8b8ab1e203583dc11d686ac53a4e0bba29af1c9",
    "lab": "11497cc85ce5751456bba271dee7a38aa217fef9",
    "probe": "5d0664810d3e26cb5281b4be20be270b3877c38f",
}


def stage(repo, dest, revision):
    if revision == "probe":
        paths = ["research/call_context/call_context.py", "research/call_context/test_call_context.py"]
    else:
        paths = [f"src/offline/{m}.py" for m in
                 ("__init__", "method", "entrypoint", "flow", "log", "finite_state_machine")]
        if revision == "lab":
            paths.extend(["src/log_text.py", "src/offline/callsite_fsm.py"])
    for path in paths:
        dst = dest / path
        dst.parent.mkdir(exist_ok=True, parents=True)
        dst.write_bytes(subprocess.check_output(
            ["git", "-C", str(repo), "cat-file", "blob", f"{PINS[revision]}:{path}"]
        ))


def extract_all(repo):
    with TemporaryDirectory(dir=Path.cwd()) as temp:
        result = {c.name: {} for c in cases()}
        for revision in ("upstream", "lab"):
            dest = Path(temp) / revision
            stage(repo, dest, revision)
            data = subprocess.check_output(
                [sys.executable, "-IB", str(HERE / "pinned.py"), revision, str(dest)],
                cwd=dest, timeout=60,
            )
            batch = json.loads(data)
            if revision == "upstream":
                shrink = batch["shrink"]
            for name, row in batch["models"].items():
                result[name].update(row)

        # The old MRE probe only depends on the standard library.
        stage(repo, Path(temp), "probe")
        sys.path.insert(0, str(Path(temp) / "research/call_context"))
        try:
            from call_context import explore
            from test_call_context import execute_control, fixture
            return result, explore, execute_control(), fixture(), shrink
        finally:
            sys.path.pop(0)


def fixture_for(program):
    """Single synthetic FLOW representation for probe and both extractors."""
    ops, edges = cfg(program)
    methods = {}
    catalog = {}
    for method in program:
        g = {"method_node_id": method, "method_full_name": method, "start_node_id": method,
             "nodes": [], "edges": [], "return_node_ids": []}
        methods[method] = g
        for pc, op in ops.items():
            if pc.split(":")[0] != method:
                continue
            for dst in edges.get(pc, ()):
                g["edges"].append({"source_id": pc, "target_id": dst, "condition": ""})
            if not op:
                continue
            if op.isupper():
                catalog[op] = method
            if op == ".":
                g["return_node_ids"].append(pc)
            g["nodes"].append({
                "node_id": pc, "kind": "return" if op == "." else "call", "code": op,
                "call_node_ids": [] if op == "." else [op if op.isupper() else pc],
                "callee_full_names": [] if op == "." else [op if op.islower() else "log"],
                "internal_callee_full_names": [op] if op.islower() else [],
            })
    return {"entrypoint_full_name": "r", "methods": methods}, catalog


def extract(case, revision):
    from src.offline.finite_state_machine import LogFlowExtractor
    from src.offline.flow import EntrypointFlowResult, SemanticFlowGraph, SemanticUnit, SemanticUnitKind
    from src.offline.log import LogTemplateWithMethod

    plain, catalog = fixture_for(case.program)
    flow = EntrypointFlowResult("r", "r", "r")
    for method, graph in plain["methods"].items():
        target = SemanticFlowGraph(method, method, method)
        flow.semantic_graphs[method] = target
        for node in graph["nodes"]:
            target.nodes[node["node_id"]] = SemanticUnit(
                **{**node, "kind": SemanticUnitKind(node["kind"])}, line="1")
        target.return_node_ids = set(graph["return_node_ids"])
        for edge in graph["edges"]:
            target.add_edge(**edge)
    # All log texts deliberately collide. Only physical CALL IDs are observable.
    templates = [LogTemplateWithMethod(call_node_id=key, method_name=owner, method_node_id=owner,
                                      raw_template="same", tokens=["same"], static_count=1)
                 for key, owner in catalog.items()]
    modes = {"up": {}} if revision == "upstream" else {
        "lab": {}, "root_only": {"resolve_root_returns": True}, "context": {"callsite_context": True},
    }
    result = {}
    for mode, flags in modes.items():
        fsm = LogFlowExtractor(templates, max_call_depth=DEPTH, **flags).extract(flow)
        arcs = {}
        for edge in fsm.transitions:
            arcs.setdefault(edge.source, []).append((edge.log_call_node_id, edge.target))
        returned = {i for i, s in fsm.states.items() if s.kind == "RETURN_SEGMENT"}
        for label, final in [(mode, returned)] + ([("up_native", fsm.terminals)] if mode == "up" else []):
            words, pairs = language(fsm.start_states, arcs, final, case.limit)
            limits = fsm.diagnostics.get("interprocedural_limits", [])
            result[label] = {
                "accepted": sorted(words), "states": len(fsm.states), "edges": len(fsm.transitions),
                "pairs": pairs, "limited": int(bool(limits)),
                "recursion_warning": int(any("recursive call into" in reason for reason in limits)),
                "incomplete_states": sum(s.kind == "INCOMPLETE_SEGMENT" for s in fsm.states.values()),
            }
            if mode == "context":
                result[label]["explored"] = fsm.diagnostics["explored_configurations"]
    return result


def shrink_mre():
    """Exhaust subsequences of the old control, including deleting the leaf log."""
    checked, witnesses = 0, {}
    for n in range(1, 6):
        for sub in sorted(set(combinations("AfBfD", n))):
            if "f" not in sub:
                continue
            for leaf in ("X", ""):
                if not leaf and not set(sub) - {"f"}:
                    continue  # unsupported empty catalog
                case = Case("deletion", "shrink", {"r": ("".join(sub),), "f": (leaf,)})
                row = extract(case, "upstream")["up"]
                checked += 1
                oracle = reference(case)
                actual = set(row["accepted"])
                if not actual - oracle:
                    continue
                if oracle - actual:
                    category = "extra_and_missing"
                elif not row["limited"]:
                    category = "extra_without_limit"
                else:
                    continue
                # Both classes require the leaf log. Keep the shortest instance.
                if category not in witnesses:
                    witnesses[category] = {
                        "program": case.program, "reference": sorted(oracle),
                        "extra": sorted(actual - oracle), "missing": sorted(oracle - actual),
                        "limited": row["limited"], "recursion_warning": row["recursion_warning"],
                    }
    return {"checked": checked, "witnesses": witnesses}


def checked_extract(case, revision):
    """Metamorphic checks on iteration order with unchanged physical labels."""
    result = extract(case, revision)
    for methods, arms in ((True, False), (False, True), (True, True)):
        items = list(case.program.items())
        if methods:
            items.reverse()
        alternate = replace(case, program={k: v[::-1] if arms else v for k, v in items})
        reordered = extract(alternate, revision)
        for key in result:
            if result[key]["accepted"] != reordered[key]["accepted"]:
                raise AssertionError((case.name, key, methods, arms))
    return result


if __name__ == "__main__":
    revision, source = sys.argv[1:]
    sys.path.insert(0, source)
    print(json.dumps({
        "models": {c.name: checked_extract(c, revision) for c in cases()},
        "shrink": shrink_mre() if revision == "upstream" else None,
    }))
