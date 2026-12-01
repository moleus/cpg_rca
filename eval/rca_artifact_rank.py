"""Rank paired log windows using RPC evidence discovered in a deployment's saved FLOW."""
import argparse
import json
from pathlib import Path

from eval.rca_flow_projection import graph_scores, project
from eval.rca_rank import SIGNALS, fuse, log_scores, profiles, ranked
from eval.rca_registered_rpc import registrations


def diagnose(catalog, before, after, limit):
    rows = profiles(before, after)
    signals = log_scores(rows)
    _, rpc, reasons = graph_scores(catalog, before, after)
    groups = ranked(fuse([*(signals[k] for k in SIGNALS), rpc]))
    selected = []
    tied = False
    for group in groups:
        if len(selected) + len(group["services"]) > limit:
            tied = len(selected) < limit
            break
        for service in group["services"]:
            paths = [dict(call_id=x["call_id"], symptom_service=x["symptom_service"],
                          before=x["before"], after=x["after"], **route)
                     for x in reasons.get(service, ()) for route in x["routes"] if route["target"] == service]
            selected.append({"service": service, "score": group["score"],
                             "signals": [k for k in SIGNALS if signals[k].get(service, 0) > 0],
                             "rpc_witnesses": paths[:2], "rpc_witness_count": len(paths)})
    return {"candidates": selected, "tied_at_budget": tied, "rpc_candidates": len(rpc),
            "semantics": "inspection priority; an RPC witness is a static candidate"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("artifacts", type=Path, help="directory with service FLOW/trie artifacts for this build")
    parser.add_argument("input", type=Path, help="JSON with before/after [service, message, count] rows")
    parser.add_argument("--cpg-root", type=Path, help="per-service raw export.dot directories for typed Java providers; requires gvpr")
    parser.add_argument("--limit", type=int, default=3)
    parser.add_argument("--require-fsm", action="store_true", help="require the logger in a saved FSM transition")
    args = parser.parse_args()
    if args.limit < 1:
        parser.error("--limit must be positive")
    if not any(args.artifacts.glob("*/*.flow.json")) or not any(args.artifacts.glob("*/trie.json")):
        parser.error("artifacts must contain per-service FLOW files and trie catalogs")
    if args.cpg_root and not args.cpg_root.is_dir():
        parser.error("--cpg-root must identify a directory")
    try:
        registry = registrations(args.artifacts, args.cpg_root)
    except FileNotFoundError as e:
        if e.filename == "gvpr":
            parser.error("Java CPG evidence requires Graphviz gvpr on PATH")
        raise
    catalog = project(args.artifacts, registry=registry, require_fsm=args.require_fsm)
    data = json.loads(args.input.read_bytes())
    report = diagnose(catalog, data["before"], data["after"], args.limit)
    report["graph"] = {
        "contracts_with_one_provider": sum(len(owners) == 1 for owners in registry.values()),
        "ambiguous_contracts": sorted(k for k, owners in registry.items() if len(owners) > 1),
        "caller_provider_pairs": sum(len(entry["targets"]) for entry in catalog.values()),
        "require_fsm": args.require_fsm,
    }
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
