"""Compare both FSM modes on the same templates and FLOW objects.

This measures model coverage and construction cost. It does not measure RCA
accuracy. Limits and opaque external calls remain part of the output.
"""

import argparse
import hashlib
import json
import platform
import statistics
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import networkx as nx

from builder import load_cpg, serialize_fsm
from src.offline.entrypoint import EntrypointDetector
from src.offline.finite_state_machine import LogFlowExtractor
from src.offline.flow import EntrypointFlow
from src.offline.log import build_templates_from_cpg


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def compare(dot_path, repetitions, flow_max_depth, max_context_states, max_output_states, max_output_transitions):
    graph = load_cpg(dot_path, dot_parser="joern")
    templates = build_templates_from_cpg(graph)
    constructor = EntrypointFlow(graph, max_depth=flow_max_depth)
    entrypoints = EntrypointDetector(graph).detect()
    points = {str(t.call_node_id): str(t.method_node_id) for t in templates}
    rows = []
    totals = {mode: {"visible": set(), "seconds": []} for mode in ("legacy", "callsite_context")}
    for entrypoint in entrypoints:
        flow = constructor.build(entrypoint.node_id)
        owners = {str(g.method_node_id) for g in flow.semantic_graphs.values()}
        reachable = {call for call, owner in points.items() if owner in owners}
        row = {"entrypoint": entrypoint.full_name, "reachable": len(reachable)}
        variants = {}
        for repetition in range(repetitions):
            order = (False, True) if repetition % 2 == 0 else (True, False)
            for enabled in order:
                mode = "callsite_context" if enabled else "legacy"
                started = time.perf_counter()
                machine = LogFlowExtractor(
                    templates, callsite_context=enabled,
                    max_context_states=max_context_states,
                    max_output_states=max_output_states,
                    max_output_transitions=max_output_transitions,
                ).extract(flow)
                seconds = time.perf_counter() - started
                payload = json.dumps(serialize_fsm(machine), sort_keys=True).encode()
                visible = {str(t.log_call_node_id) for t in machine.transitions} & reachable
                record = variants.setdefault(mode, {
                    "seconds": [], "sha256": [], "visible_call_ids": sorted(visible),
                    "states": len(machine.states), "transitions": len(machine.transitions),
                    "terminal_states": len(machine.terminals),
                    "incomplete_states": sum(s.kind == "INCOMPLETE_SEGMENT" for s in machine.states.values()),
                    "limits": machine.diagnostics.get("interprocedural_limits", []),
                    "log_contexts": machine.diagnostics.get("log_contexts"),
                    "explored_configurations": machine.diagnostics.get("explored_configurations"),
                    "required_output": machine.diagnostics.get("required_output"),
                    "output_status": machine.diagnostics.get("output_status"),
                })
                record["seconds"].append(seconds)
                record["sha256"].append(hashlib.sha256(payload).hexdigest())
                totals[mode]["visible"].update(visible)
        for mode, record in variants.items():
            if len(set(record["sha256"])) != 1:
                raise RuntimeError(f"FSM changed between runs: {dot_path.parent.name}/{entrypoint.name}/{mode}")
            record["seconds_median"] = statistics.median(record["seconds"])
            totals[mode]["seconds"].append(record["seconds_median"])
        row["variants"] = variants
        rows.append(row)
    summary = {}
    for mode, values in totals.items():
        records = [row["variants"][mode] for row in rows]
        limits = Counter()
        for record in records:
            for note in record["limits"]:
                limits[note.split(" in ")[0].split(" at ")[0]] += 1
        summary[mode] = {
            "visible_unique": len(values["visible"]),
            "visible_pooled": sum(len(record["visible_call_ids"]) for record in records),
            "zero_visible_entrypoints": sum(not record["visible_call_ids"] for record in records),
            "states": sum(record["states"] for record in records),
            "transitions": sum(record["transitions"] for record in records),
            "incomplete_states": sum(record["incomplete_states"] for record in records),
            "entrypoints_with_limits": sum(bool(record["limits"]) for record in records),
            "sum_entrypoint_median_seconds": sum(values["seconds"]),
            "limits": dict(limits),
        }
    return {
        "dot_sha256": sha(dot_path), "nodes": len(graph), "edges": graph.number_of_edges(),
        "templates": len(templates), "entrypoints": len(rows),
        "summary": summary, "rows": rows,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--services-dir", type=Path, default=Path("services"))
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--service", action="append")
    parser.add_argument("--repetitions", type=int, default=3)
    parser.add_argument("--flow-max-depth", type=int, default=5)
    parser.add_argument("--max-context-states", type=int, default=50_000)
    parser.add_argument("--max-output-states", type=int, default=50_000)
    parser.add_argument("--max-output-transitions", type=int, default=100_000)
    args = parser.parse_args(argv)
    if args.repetitions < 1:
        parser.error("--repetitions must be positive")
    root = Path(__file__).resolve().parents[1]
    files = sorted(args.services_dir.glob("*/export.dot"))
    if args.service:
        files = [p for p in files if p.parent.name in args.service]
    if not files:
        parser.error("No matching export.dot files")
    result = {
        "meta": {
            "commit": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip(),
            "python": platform.python_version(), "networkx": nx.__version__,
            "platform": platform.platform(), "args": vars(args) | {"services_dir": str(args.services_dir), "output": str(args.output)},
            "measurement": "Repeated extraction from the same in-memory templates and FLOW; excludes DOT loading and FLOW construction.",
            "metric_scope": "Visible logger CALLs and model construction, not RCA accuracy or dynamic path completeness.",
            "code_sha256": {
                str(path.relative_to(root)): sha(path) for path in [
                    root / "src/offline/callsite_fsm.py", root / "src/offline/finite_state_machine.py",
                    root / "src/offline/flow.py", root / "src/offline/log.py", Path(__file__),
                ]
            },
        }, "services": {},
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    for path in files:
        result["services"][path.parent.name] = compare(
            path, args.repetitions, args.flow_max_depth, args.max_context_states,
            args.max_output_states, args.max_output_transitions,
        )
        args.output.write_text(json.dumps(result, indent=2) + "\n")
        print(json.dumps({"service": path.parent.name, "summary": result["services"][path.parent.name]["summary"]}), flush=True)


if __name__ == "__main__":
    main()
