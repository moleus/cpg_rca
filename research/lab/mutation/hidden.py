"""Round 2: hidden faults. Does a code graph help when the symptom is far from the root cause?

One shard of one subject (all steps deterministic):
1. run the original program twice on the fixed workload (logs and outputs must be identical);
2. mutants = round-1 operators (same ids as e21) + round-2 value operators (mutate_hidden.py);
   this shard takes every N-th mutant;
3. run every mutant in a subprocess (runner.py);
4. RANK PHASE (no labels): every method orders all statement lines from the healthy
   and faulty logs, the code and the graphs; dense ranks are saved to rankings.npz;
5. LABEL PHASE (after rankings.npz is closed): labels, symptom-to-root distances
   (oracle log lines and line coverage of the faulty run) and per-method metrics.
The merge, bootstrap and tables are in hidden_score.py.

Usage:
  python -m research.lab.mutation.hidden --subject orderpipe --shard 0 --shards 4 --out out/hidden
  options: --dot <Joern DOT> (round-1 FLOW references), --drop-logs 0.5 --drop-seed 1
  (log-density: a share of the log statements is switched off), --drop-sweep 0.25:1,0.5:1
  (more density configurations on the same mutant runs, without controls), --families
  data,call,control,all (G_data edge-family ablation), --limit N (smoke test).
"""

from __future__ import annotations

import argparse
import json
import random
import signal
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

from research.lab.mutation.astgraph import CodeGraph
from research.lab.mutation.experiment import ROOT, SUBJECTS as ROUND1_SUBJECTS, run_version, spread
from research.lab.mutation.hidden_methods import (Ranker, false_alarms, localize_hidden, text_unpaired_v,
                                                 unpaired_anomaly_v, unpaired_groups)
from research.lab.mutation.localize import unpaired_anomaly
from research.lab.mutation.localize import (SourceIndex, first_divergence, m0_random, m1_text_bag, m1s_text_seq,
                                            m1u_text_unpaired, m2_fsm, m2u_flow_unpaired, m4_sbfl)
from research.lab.mutation.mutate import Program
from research.lab.mutation.mutate_hidden import ROUND1_OPERATORS, generate_all

SUBJECTS = {
    "shopflow": dict(ROUND1_SUBJECTS["shopflow"]),
    "orderpipe": {
        "source": "research/lab/mutation/subjects/orderpipe.py",
        "dot": None,
        "targets": ["CustomerService", "PriceCache", "Pricing", "TaxService", "RiskService", "Inventory",
                    "PaymentService", "LoyaltyService", "ShippingService", "FulfillmentQueue", "Dispatcher",
                    "Reconciler", "Checkout", "Platform"],
        "workload": "pipe",
        "module_constants": True,
    },
}
REWIRE_SEEDS = (1, 2, 3)
JOERN_BUDGET = 900  # seconds per shard for the Joern FLOW references; later mutants go without them
SYMPTOM_SEEDS = (1, 2, 3)


# ── helpers ─────────────────────────────────────────────────────────────────


def dense_ranks(scores: dict, index: dict) -> np.ndarray:
    """0 = most suspicious; equal scores share a rank; unscored lines share the last rank."""
    values = np.full(len(index), -np.inf)
    for line, score in scores.items():
        position = index.get(int(line))
        if position is not None:
            values[position] = score
    unique = np.unique(values)
    return (len(unique) - 1 - np.searchsorted(unique, values)).astype(np.int16)


def tie_rank(ranks: np.ndarray, position: int) -> tuple[float, int, int]:
    value = ranks[position]
    greater = int((ranks < value).sum())
    equal = int((ranks == value).sum())
    return greater + (equal + 1) / 2, greater, equal


def top_k(greater: int, equal: int, k: int) -> float:
    return min(1.0, max(0.0, (k - greater) / equal))


def filter_logs(payload: dict, dropped: set) -> dict:
    """Switch off log statements: drop the records printed by those lines (oracle lines)."""
    if not dropped:
        return payload
    keep = [i for i, site in enumerate(payload.get("sites", [])) if site not in dropped]
    out = dict(payload)
    out["records"] = [payload["records"][i] for i in keep]
    out["sites"] = [payload["sites"][i] for i in keep]
    return out


def with_alarm(seconds: int, job):
    def stop(signum, frame):
        raise TimeoutError

    previous = signal.signal(signal.SIGALRM, stop)
    signal.alarm(seconds)
    try:
        return job()
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, previous)


# ── label phase: symptom-to-root distances ──────────────────────────────────


def _by_request(payload: dict, program) -> tuple[dict, dict, list]:
    events, sites, order = {}, {}, []
    for record, site in zip(payload["records"], payload.get("sites", [None] * len(payload["records"]))):
        rid = record["rid"]
        if rid not in events:
            events[rid], sites[rid] = [], []
            order.append(rid)
        events[rid].append(f'{record["level"]} {record["message"]}')
        sites[rid].append(program.stmt_line.get(site, site) if site is not None else None)
    return events, sites, order


def hop_bin(hop: float) -> str:
    if hop == float("inf"):
        return "none"
    return str(int(hop)) if hop < 4 else "4+"


def symptom_distances(label: dict, healthy: dict, faulty: dict, program, graph) -> dict:
    """Distances between the first deviating log site (oracle) and the mutated (function, line)."""
    h_events, h_sites, order = _by_request(healthy, program)
    f_events, f_sites, f_order = _by_request(faulty, program)
    order += [rid for rid in f_order if rid not in h_events]
    fn, line = label["function"], label["line"]
    readers = None
    if fn == "<module>":
        name = next((top.targets[0].id for top in program.module_constants if top.lineno == line), None)
        readers = graph.readers_of_constant(name) if name else []
    coverage = {rid: {program.stmt_line[l] for l in lines if l in program.stmt_line}
                for rid, lines in faulty.get("coverage", {}).items()}
    rows = []
    for rid in order:
        h, f = h_events.get(rid, []), f_events.get(rid, [])
        i = first_divergence(h, f)
        if i is None:
            continue
        hs, fs = h_sites.get(rid, []), f_sites.get(rid, [])
        dev = [s[i] for s in (fs, hs) if i < len(s) and s[i] is not None]
        kind = "deviating_site"
        if not dev and i > 0 and hs[i - 1] is not None:
            dev, kind = [hs[i - 1]], "last_agreeing_site"
        if not dev:
            rows.append({"rid": rid, "kind": "no_site"})
            continue
        best = None
        for site in dev:
            site_fn = program.function_of.get(site, "?")
            if fn == "<module>":
                hop = 1 + min((graph.hop(site_fn, r) for r in readers), default=float("inf"))
                relation = "module"
            else:
                hop = 0 if site_fn == fn else graph.hop(site_fn, fn)
                if site_fn == fn:
                    relation = "same_function"
                elif "." in site_fn and "." in fn and site_fn.split(".")[0] == fn.split(".")[0]:
                    relation = "same_class"
                else:
                    relation = "other_class"
            candidate = (hop, abs(site - line), relation, site)
            if best is None or candidate[:2] < best[:2]:
                best = candidate
        executed = None if label["import_time"] else (line in coverage.get(rid, set()))
        rows.append({"rid": rid, "kind": kind, "hop": best[0], "line_dist": best[1], "relation": best[2],
                     "site": best[3], "executed": executed})
    located = [r for r in rows if r["kind"] != "no_site"]
    out = {"n_deviating": len(rows), "n_located": len(located)}
    if not located:
        out.update({"first": None, "min_hop_bin": "no_site", "first_hop_bin": "no_site"})
        return out
    first = located[0]
    nearest = min(located, key=lambda r: (r["hop"], r["line_dist"]))
    executed = [r["executed"] for r in located if r["executed"] is not None]
    out.update({
        "first": {k: first[k] for k in ("rid", "kind", "hop", "line_dist", "relation", "site", "executed")},
        "first_hop_bin": hop_bin(first["hop"]),
        "min_hop": nearest["hop"], "min_hop_bin": hop_bin(nearest["hop"]),
        "min_line_dist": min(r["line_dist"] for r in located), "min_relation": nearest["relation"],
        "request": ("import_time" if first["executed"] is None
                    else "same_request" if first["executed"] else "cross_request"),
        "frac_deviating_executed": (sum(executed) / len(executed)) if executed else None,
    })
    return out


def mutant_metrics(ranks: np.ndarray, label: dict, index: dict, fn_positions: dict) -> dict:
    position = index[label["line"]]
    rank, greater, equal = tie_rank(ranks, position)
    best = np.array([ranks[p].min() for p in fn_positions.values()])
    names = list(fn_positions)
    target = names.index(label["function"])
    f_rank, f_g, f_e = tie_rank(best, target)
    return {"lines": rank, "exam": rank / len(index), "line_top1": top_k(greater, equal, 1),
            "line_top10": top_k(greater, equal, 10), "fn_rank": f_rank,
            "fn_top1": top_k(f_g, f_e, 1), "fn_top3": top_k(f_g, f_e, 3), "fn_top5": top_k(f_g, f_e, 5)}


# ── main ────────────────────────────────────────────────────────────────────


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="round-2 hidden-fault study, one shard")
    parser.add_argument("--subject", choices=sorted(SUBJECTS), required=True)
    parser.add_argument("--dot", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--shard", type=int, default=0)
    parser.add_argument("--shards", type=int, default=1)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--timeout", type=float, default=20.0)
    parser.add_argument("--limit", type=int)
    parser.add_argument("--operators", choices=("all", "round1", "hidden"), default="all")
    parser.add_argument("--drop-logs", type=float, default=0.0, help="share of log statements switched off")
    parser.add_argument("--drop-seed", type=int, default=1)
    parser.add_argument("--drop-sweep", default="",
                        help="extra configurations on the same mutant runs, e.g. 0.25:1,0.5:1 (no controls)")
    parser.add_argument("--families", default="", help="extra G_data edge families, e.g. data,call,control,all")
    parser.add_argument("--no-controls", action="store_true", help="skip rewired/random-symptom controls")
    parser.add_argument("--tag", default="")
    args = parser.parse_args(argv)

    started = time.perf_counter()
    spec = SUBJECTS[args.subject]
    source_path = (ROOT / spec["source"]).resolve()
    source = source_path.read_text(encoding="utf-8")
    filename = str(source_path)
    program = Program(source, spec["targets"], module_constants=spec["module_constants"])
    graph = CodeGraph(program)
    healthy = run_version(source, filename, spec["workload"], args.timeout)
    again = run_version(source, filename, spec["workload"], args.timeout)
    if healthy["status"] != "ok" or healthy["records"] != again["records"] or healthy["results"] != again["results"]:
        raise SystemExit(f"the original program is not deterministic or fails: {healthy.get('status')}")

    mutants = generate_all(program, args.subject, graph)
    if args.operators == "round1":
        mutants = [m for m in mutants if m.operator in ROUND1_OPERATORS]
    elif args.operators == "hidden":
        mutants = [m for m in mutants if m.operator not in ROUND1_OPERATORS]
    total_mutants = len(mutants)
    mutants = [m for i, m in enumerate(mutants) if i % args.shards == args.shard]
    mutants = spread(mutants, args.limit)
    print(f"[{args.subject} shard {args.shard}/{args.shards}] {len(mutants)} of {total_mutants} mutants, "
          f"{len(program.universe)} statement lines, {len(graph.log_sites)} log sites", flush=True)
    with ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
        payloads = list(pool.map(lambda m: run_version(m.source, filename, spec["workload"], args.timeout), mutants))
    run_seconds = time.perf_counter() - started

    model, model_info = None, {"dot": str(args.dot) if args.dot else None, "available": False}
    if args.dot is not None and Path(args.dot).is_file():
        try:
            from research.lab.mutation.code_model import CodeModel

            def build():
                m = CodeModel(Path(args.dot), program.stmt_line, mode="fixed")
                return m, {"cpg_nodes": m.graph.number_of_nodes(), "templates": len(m.templates),
                           "flow_methods": len(m.methods), "log_units_in_flow": len(m.log_units)}

            model_started = time.perf_counter()
            model, described = with_alarm(300, build)
            model_info = {"dot": str(args.dot), "available": True, "fixed": described,
                          "build_seconds": round(time.perf_counter() - model_started, 1)}
        except Exception as error:  # noqa: BLE001 - report and continue without the Joern references
            model_info["error"] = f"{type(error).__name__}: {error}"[:500]

    # The baseline configuration, then the log-density sweep (same mutant runs, fewer log statements).
    configs = [(args.drop_logs, args.drop_seed, args.tag, not args.no_controls)]
    for item in [x for x in args.drop_sweep.split(",") if x]:
        fraction, seed = item.split(":")
        configs.append((float(fraction), int(seed), f"drop{round(100 * float(fraction))}s{seed}", False))
    for drop_logs, drop_seed, tag, controls in configs:
        evaluate(args, program, graph, healthy, mutants, payloads, total_mutants, model, model_info,
                 drop_logs, drop_seed, tag, controls, run_seconds, started)
    return 0


def evaluate(args, program, graph, healthy, mutants, payloads, total_mutants, model, model_info,
             drop_logs, drop_seed, tag, controls, run_seconds, started):
    """Rank phase, then label phase, for one log configuration."""
    name = args.subject + (f"-{tag}" if tag else "") + f"-s{args.shard}of{args.shards}"
    out = args.out / name
    out.mkdir(parents=True, exist_ok=True)
    dropped: set = set()
    sites = sorted(graph.log_sites)
    if drop_logs > 0:
        rng = random.Random(drop_seed)
        dropped = set(rng.sample(sites, round(drop_logs * len(sites))))
    graph.set_active_sites(set(sites) - dropped)
    healthy_view = filter_logs(healthy, dropped)
    if dropped:
        model = None  # the Joern references do not support switched-off log statements
    # Code models (no labels).
    index = {line: i for i, line in enumerate(program.universe)}
    rankers = {"orig": Ranker(graph)}
    if controls:
        for seed in REWIRE_SEEDS:
            rankers[f"rw{seed}"] = Ranker(graph.rewired(seed))
            rankers[f"rwS{seed}"] = Ranker(graph.rewired(seed, types=("field", "key")))
    source_index = SourceIndex(program)
    families = [f for f in args.families.split(",") if f]

    # RANK PHASE: logs, code, graphs (and line coverage for M4 only). No labels.
    rank_started = time.perf_counter()
    outcomes, ranks_by_method, rank_mids, detected = [], {}, [], []
    joern_seconds, joern_done = 0.0, 0
    for mutant, payload in zip(mutants, payloads):
        view = filter_logs(payload, dropped)
        visible = payload["status"] == "ok" and view["records"] != healthy_view["records"]
        executed = sorted({program.stmt_line[l] for lines in payload.get("coverage", {}).values()
                           for l in lines if l in program.stmt_line})
        outcomes.append({"mid": mutant.mid, "status": payload["status"], "visible": visible,
                         "outputs_differ": payload.get("results") != healthy["results"],
                         "aborted_requests": len(payload.get("aborted", [])), "executed_lines": executed})
        if not visible:
            continue
        methods = {
            "M0_random": m0_random(mutant.mid, program)["lines"],
            "M1_text_bag": m1_text_bag(healthy_view, view, source_index)["lines"],
            "M1u_text_unpaired": m1u_text_unpaired(healthy_view, view, source_index)["lines"],
            "M4_sbfl": m4_sbfl(healthy_view, view, program)["lines"],
        }
        m1s = m1s_text_seq(healthy_view, view, source_index)["lines"]
        methods["M1s_text_seq"] = m1s
        if controls:
            methods["M1uv_text_unpaired"] = text_unpaired_v(healthy_view, view, source_index)
            outcomes[-1]["flagged_u"] = len(unpaired_groups(healthy_view, view, graph)[1])
            outcomes[-1]["flagged_uv"] = len(unpaired_groups(healthy_view, view, graph, unpaired_anomaly_v)[1])
        if model is not None and joern_seconds < JOERN_BUDGET:
            joern_started = time.perf_counter()
            methods["J_M2f_flow"] = m2_fsm(healthy_view, view, model, None)["lines"]
            methods["J_M3b_site_perm"] = m2_fsm(healthy_view, view, model, None, site_seed=7)["lines"]
            methods["J_M2u_flow_unpaired"] = m2u_flow_unpaired(healthy_view, view, model)["lines"]
            joern_seconds += time.perf_counter() - joern_started
            joern_done += 1
        hidden = localize_hidden(mutant.mid, healthy_view, view, rankers, m1s_scores=m1s,
                                 rewire_seeds=REWIRE_SEEDS if controls else (),
                                 symptom_seeds=SYMPTOM_SEEDS if controls else (),
                                 unpaired=controls, family_variants=families if controls else ())
        methods.update({k: v["lines"] for k, v in hidden.items()})
        rank_mids.append(mutant.mid)
        detected.append({k: bool(v) for k, v in methods.items()})
        for method, scores in methods.items():
            ranks_by_method.setdefault(method, {})[mutant.mid] = dense_ranks(scores, index)
    method_names = sorted(ranks_by_method)
    arrays = {m: np.stack([ranks_by_method[m].get(mid, np.full(len(index), np.iinfo(np.int16).max, np.int16))
                           for mid in rank_mids]) if rank_mids else np.zeros((0, len(index)), np.int16)
              for m in method_names}
    np.savez_compressed(out / "rankings.npz", mids=np.array(rank_mids), universe=np.array(program.universe),
                        **{m.replace(":", "__"): a for m, a in arrays.items()})
    rank_seconds = time.perf_counter() - rank_started
    # Rankings are saved and closed. LABEL PHASE.

    labels = {m.mid: m.label() for m in mutants}
    universe = program.universe
    fn_positions: dict = {}
    for line in universe:
        fn_positions.setdefault(program.function_of[line], []).append(index[line])
    fn_positions = dict(sorted(fn_positions.items()))
    with (out / "mutants.jsonl").open("w") as handle:
        for o, payload in zip(outcomes, payloads):
            label = labels[o["mid"]]
            row = {**label, **{k: v for k, v in o.items() if k != "executed_lines"}}
            if o["status"] == "ok" and not o["visible"]:
                if not label["import_time"] and label["line"] not in set(o["executed_lines"]):
                    row["visibility"] = "silent_not_executed"
                elif o["outputs_differ"]:
                    row["visibility"] = "silent_wrong_output"
                else:
                    row["visibility"] = "silent_same_output"
            else:
                row["visibility"] = "visible" if o["visible"] else o["status"]
            if o["visible"]:
                row["distance"] = symptom_distances(label, healthy_view, filter_logs(payload, dropped), program, graph)
            handle.write(json.dumps(row) + "\n")
    with (out / "per_mutant_method.jsonl").open("w") as handle:
        for row_index, mid in enumerate(rank_mids):
            label = labels[mid]
            for method in method_names:
                if mid not in ranks_by_method[method]:
                    continue
                metrics = mutant_metrics(arrays[method][row_index], label, index, fn_positions)
                metrics.update({"mid": mid, "method": method, "detected": detected[row_index].get(method, False)})
                handle.write(json.dumps(metrics) + "\n")
    meta = {"subject": args.subject, "shard": args.shard, "shards": args.shards, "tag": tag, "controls": controls,
            "mutants_total": total_mutants, "mutants_in_shard": len(mutants), "visible": len(rank_mids),
            "statement_lines": len(universe), "functions": len(fn_positions),
            "log_sites": len(graph.log_sites), "active_log_sites": len(graph.active_sites),
            "dropped_log_sites": sorted(dropped), "drop_logs": drop_logs, "drop_seed": drop_seed,
            "graph": graph.describe(), "code_model": {**model_info, "mutants_with_joern_methods": joern_done,
                                                      "joern_method_seconds": round(joern_seconds, 1)},
            "families": families,
            "false_alarms": ({"requests": len(healthy["results"]),
                              "template_detector": false_alarms(healthy_view, unpaired_anomaly),
                              "value_detector": false_alarms(healthy_view, unpaired_anomaly_v)} if controls else None),
            "healthy_requests": len(healthy["results"]), "healthy_records": len(healthy["records"]),
            "healthy_records_active": len(healthy_view["records"]),
            "healthy_line_coverage": len({program.stmt_line[l] for ls in healthy["coverage"].values()
                                          for l in ls if l in program.stmt_line}),
            "run_seconds": round(run_seconds, 1), "rank_seconds": round(rank_seconds, 1),
            "total_seconds": round(time.perf_counter() - started, 1)}
    (out / "meta.json").write_text(json.dumps(meta, indent=1))
    print(json.dumps({k: meta[k] for k in ("visible", "run_seconds", "rank_seconds", "total_seconds")}), flush=True)


if __name__ == "__main__":
    raise SystemExit(main())
