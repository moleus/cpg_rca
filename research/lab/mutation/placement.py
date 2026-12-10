"""e27: CPG-guided log placement, and a log-density sweep (same machinery).

Question (e27): the code graph shows where logs are missing. If we may add K
log statements, where should they go so that faults become visible in logs and
easy to localize? Strategies choose K probe positions WITHOUT mutant labels or
mutation results:
- cpg_greedy_w / cpg_greedy_u: repeatedly split the largest "blind block" (a
  connected part of the FLOW unit graph that contains no active log site),
  weighted by how many healthy requests execute each line (w) or unweighted (u);
  the probe chosen is the one that makes the largest remaining part smallest;
- function_entry: first statement of the functions with the fewest logs;
- error_paths: `raise` / `return` statements inside an `if` or `except` block
  that has no log;
- random_s0/s1/s2: K random positions (3 seeds).
K in {5, 10, 20, 40}. Question (density sweep): remove a random 25/50/75 % of
the ORIGINAL log statements (3 seeds); does the graph advantage (M2f over M1s)
grow when logs are sparse?

Mechanics. One "probed" variant of the subject has a probe before EVERY
candidate statement: `probe_log.info("probe qab"); <statement>` on the same
line, so all line numbers and mutant labels stay valid. It gets ONE Joern
export. Every mutant is transplanted into the probed variant and run ONCE.
A configuration (enabled probes, disabled original logs) is applied afterwards
by dropping records, which is the same as a runtime switch because logging has
no side effects on the subject. In the code model, a disabled log call is an
ordinary statement (CodeModel.set_active_log_calls).

Metrics per configuration: share of mutants visible in logs; share of the
"silent, wrong output" mutants (at K=0) that become visible; wasted lines and
EXAM of M1s_text_seq and M2f_flow on (a) main-cohort mutants visible at K=0 and
(b) all non-equivalent main-cohort mutants (output, original logs or probe logs
differ); a mutant without any diverging log gets the chance rank (N+1)/2;
paired bootstrap differences against K=0 and against random placement with the
same K (mean of the 3 seeds); extra log records per request. The localization
functions do not receive labels; the scorer reads them.
"""

from __future__ import annotations

import argparse
import ast
import json
import random
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from research.lab.mutation.experiment import ROOT, SUBJECTS, run_version
from research.lab.mutation.localize import SourceIndex, m1s_text_seq, m2_fsm
from research.lab.mutation.mutate import Program, generate, is_log_call
from research.lab.mutation.score import mutant_metrics

PROBE_LOGGER = "lab.probe"
PROBE_VAR = "probe_log"
KS = (5, 10, 20, 40)
SEEDS = (0, 1, 2)
DENSITY = (0.25, 0.5, 0.75)
BOOT = 1000
COMPOUND = (ast.If, ast.For, ast.While, ast.Try, ast.With, ast.FunctionDef, ast.ClassDef, ast.AsyncFor,
            ast.AsyncWith, ast.AsyncFunctionDef)


@dataclass(frozen=True)
class Probe:
    pid: str
    line: int
    col: int  # utf-8 byte column of the statement start
    function: str
    error_path: bool


def probe_id(index: int) -> str:
    """Fixed length ids, so one id is never a substring of another ("qab", "qac", ...)."""
    return "q" + chr(97 + index // 26) + chr(97 + index % 26)


def probe_candidates(program: Program) -> list[Probe]:
    found: dict[int, ast.stmt] = {}
    for name, fn in program.functions.items():
        for node in ast.walk(fn):
            if not isinstance(node, ast.stmt) or isinstance(node, COMPOUND) or node is fn:
                continue
            if program._is_docstring(node) or (isinstance(node, ast.Expr) and is_log_call(node.value)):
                continue
            if node.lineno not in program.stmt_line:
                continue
            if node.lineno not in found or node.col_offset < found[node.lineno].col_offset:
                found[node.lineno] = node
    probes = []
    for index, line in enumerate(sorted(found)):
        node = found[line]
        probes.append(Probe(probe_id(index), line, node.col_offset, program.function_of[program.stmt_line[line]],
                            _is_error_path(program, node)))
    return probes


def _is_error_path(program: Program, node: ast.stmt) -> bool:
    if not isinstance(node, (ast.Raise, ast.Return)):
        return False
    parent = program.parents.get(node)
    block = next((getattr(parent, f) for f in ("body", "orelse", "handlers")
                  if isinstance(getattr(parent, f, None), list) and node in getattr(parent, f)), [])
    if any(is_log_call(n) for s in block for n in ast.walk(s)):
        return False
    current = parent
    while current is not None and not isinstance(current, ast.FunctionDef):
        if isinstance(current, (ast.If, ast.ExceptHandler)):
            return True
        current = program.parents.get(current)
    return False


def insertions(source: str, probes: list[Probe]) -> list[tuple[int, str]]:
    """(character offset in the original source, text) for every probe and the logger definition."""
    lines = source.splitlines(keepends=True)
    starts = [0]
    for line in lines:
        starts.append(starts[-1] + len(line))
    result = []
    header = next(i for i, line in enumerate(lines) if line.strip() == "import logging")
    end = starts[header] + len(lines[header].rstrip("\n"))
    result.append((end, f"; {PROBE_VAR} = logging.getLogger({PROBE_LOGGER!r})"))
    for probe in probes:
        text = lines[probe.line - 1]
        col = len(text.encode("utf-8")[: probe.col].decode("utf-8"))
        result.append((starts[probe.line - 1] + col, f'{PROBE_VAR}.info("probe {probe.pid}"); '))
    return sorted(result)


def apply_insertions(source: str, inserts) -> str:
    out, last = [], 0
    for offset, text in inserts:
        out.append(source[last:offset])
        out.append(text)
        last = offset
    out.append(source[last:])
    return "".join(out)


def transplant(original: str, mutant: str, inserts) -> str | None:
    """Apply the mutant's edit to the probed program. Probes strictly inside the edit go away with it."""
    prefix = 0
    limit = min(len(original), len(mutant))
    while prefix < limit and original[prefix] == mutant[prefix]:
        prefix += 1
    suffix = 0
    while (suffix < limit - prefix and original[len(original) - 1 - suffix] == mutant[len(mutant) - 1 - suffix]):
        suffix += 1
    a, b = prefix, len(original) - suffix
    middle = mutant[prefix: len(mutant) - suffix]
    probed = apply_insertions(original, inserts)
    a2 = a + sum(len(t) for o, t in inserts if o <= a)
    b2 = max(a2, b + sum(len(t) for o, t in inserts if o < b))
    result = probed[:a2] + middle + probed[b2:]
    try:
        compile(result, "<probed mutant>", "exec")
    except SyntaxError:
        return None
    return result


# ── configurations ─────────────────────────────────────────────────────────


def mask(payload: dict, enabled_probe_lines: frozenset, disabled_log_lines: frozenset) -> dict:
    records = []
    for record, site in zip(payload["records"], payload.get("sites") or [None] * len(payload["records"])):
        if record["logger"] == PROBE_LOGGER:
            if site in enabled_probe_lines:
                records.append(record)
        elif site is None or site not in disabled_log_lines:
            records.append(record)
    return {"status": payload["status"], "records": records, "coverage": payload.get("coverage", {}),
            "results": payload.get("results", {})}


def greedy(model, probes, probe_call, line_weight, k_max, original_log_calls) -> list[Probe]:
    """Split the largest blind block of the FLOW unit graph, k_max times."""
    undirected: dict = defaultdict(set)
    for a, targets in model.succ.items():
        for b in targets:
            undirected[a].add(b)
            undirected[b].add(a)
    active = {model.unit_of_call[c] for c in original_log_calls if c in model.unit_of_call}
    probe_unit = {p.pid: model.unit_of_call.get(probe_call.get(p.pid)) for p in probes}
    by_unit = {u: p for p, u in ((p, probe_unit[p.pid]) for p in probes) if u is not None}

    def components(nodes, blocked):
        seen, parts = set(), []
        for start in nodes:
            if start in seen or start in blocked:
                continue
            stack, part = [start], []
            seen.add(start)
            while stack:
                node = stack.pop()
                part.append(node)
                for nxt in undirected.get(node, ()):
                    if nxt in nodes and nxt not in seen and nxt not in blocked:
                        seen.add(nxt)
                        stack.append(nxt)
            parts.append(part)
        return parts

    def size(part):
        return sum(line_weight(line) for line in {model.unit_line[n] for n in part if n in model.unit_line})

    chosen: list[Probe] = []
    all_nodes = set(undirected)
    for _ in range(k_max):
        parts = sorted(components(all_nodes, active), key=lambda p: (-size(p), min(map(str, p))))
        pick = None
        for part in parts:
            options = [n for n in part if n in by_unit and by_unit[n] not in chosen]
            if not options or size(part) == 0:
                continue
            node_set = set(part)

            def worst(option):
                rest = components(node_set, active | {option})
                return (max((size(r) for r in rest), default=0), by_unit[option].line)

            pick = min(options, key=worst)
            break
        if pick is None:
            break
        chosen.append(by_unit[pick])
        active.add(pick)
    return chosen


def strategies(program, probes, model, probe_call, coverage_count, original_log_calls) -> dict:
    out: dict[str, list[Probe]] = {}
    k_max = max(KS)
    if model is not None:
        out["cpg_greedy_w"] = greedy(model, probes, probe_call, lambda line: coverage_count.get(line, 0),
                                     k_max, original_log_calls)
        out["cpg_greedy_u"] = greedy(model, probes, probe_call, lambda line: 1, k_max, original_log_calls)
    logs_per_function = Counter(program.function_of[program.stmt_line[n.lineno]]
                                for n in ast.walk(program.tree)
                                if is_log_call(n) and n.lineno in program.stmt_line)
    by_function = defaultdict(list)
    for probe in probes:
        by_function[probe.function].append(probe)
    order = sorted(by_function, key=lambda f: (logs_per_function.get(f, 0), f))
    entry = []
    for round_ in range(max(len(v) for v in by_function.values())):
        for function in order:
            if round_ < len(by_function[function]):
                entry.append(by_function[function][round_])
    out["function_entry"] = entry[:k_max]
    out["error_paths"] = [p for p in probes if p.error_path][:k_max]
    for seed in SEEDS:
        out[f"random_s{seed}"] = random.Random(seed).sample(probes, min(k_max, len(probes)))
    return out


# ── evaluation ─────────────────────────────────────────────────────────────


def bootstrap(values, rng) -> tuple:
    values = np.asarray(values, dtype=float)
    if len(values) == 0:
        return (float("nan"),) * 3
    idx = rng.integers(0, len(values), size=(BOOT, len(values)))
    means = values[idx].mean(axis=1)
    return float(values.mean()), float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))


def fmt(t, d=1):
    return "n/a" if t[0] != t[0] else f"{t[0]:.{d}f} [{t[1]:.{d}f}, {t[2]:.{d}f}]"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="e27 log placement and log-density sweep")
    parser.add_argument("--subject", choices=sorted(SUBJECTS), required=True)
    parser.add_argument("--write-probed", type=Path, help="only write the probed program (for the Joern export)")
    parser.add_argument("--dot", type=Path, help="Joern DOT of the PROBED program")
    parser.add_argument("--out", type=Path)
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--timeout", type=float, default=10.0)
    parser.add_argument("--limit", type=int, help="only this many mutants (smoke test)")
    args = parser.parse_args(argv)

    spec = SUBJECTS[args.subject]
    source_path = (ROOT / spec["source"]).resolve()
    original = source_path.read_text(encoding="utf-8")
    program = Program(original, spec["targets"], module_constants=spec["module_constants"])
    probes = probe_candidates(program)
    inserts = insertions(original, probes)
    probed = apply_insertions(original, inserts)
    if args.write_probed:
        args.write_probed.parent.mkdir(parents=True, exist_ok=True)
        args.write_probed.write_text(probed, encoding="utf-8")
        print(f"{len(probes)} probes -> {args.write_probed}")
        return 0
    started = time.perf_counter()
    probed_program = Program(probed, spec["targets"], module_constants=spec["module_constants"])
    assert probed_program.universe == program.universe, "probes changed the statement lines"
    out = args.out / args.subject
    out.mkdir(parents=True, exist_ok=True)
    filename = str(source_path)  # the probed text keeps every line number of the original file

    healthy = run_version(probed, filename, spec["workload"], args.timeout)
    again = run_version(probed, filename, spec["workload"], args.timeout)
    plain = run_version(original, filename, spec["workload"], args.timeout)
    assert healthy["records"] == again["records"], "probed program is not deterministic"
    no_probes = mask(healthy, frozenset(), frozenset())
    same_as_original = no_probes["records"] == plain["records"] and healthy["results"] == plain["results"]

    model, probe_call, original_log_calls = None, {}, set()
    if args.dot and args.dot.is_file():
        from research.lab.mutation.code_model import CodeModel
        model = CodeModel(args.dot, probed_program.stmt_line)
        for t in model.templates:
            code = str(model.graph.nodes[t.call_node_id].get("CODE", ""))
            hit = next((p.pid for p in probes if f"probe {p.pid}" in code), None)
            if hit:
                probe_call[hit] = str(t.call_node_id)
            else:
                original_log_calls.add(str(t.call_node_id))
    line_of_call = {}
    if model is not None:
        for c in original_log_calls:
            try:
                line_of_call[c] = int(str(model.graph.nodes[c].get("LINE_NUMBER", "0")).strip('"'))
            except ValueError:
                pass

    coverage_count = Counter(program.stmt_line[line] for lines in healthy["coverage"].values()
                             for line in set(lines) if line in program.stmt_line)
    chosen = strategies(program, probes, model, probe_call, coverage_count, original_log_calls)

    mutants = generate(program, args.subject)
    if args.limit:
        step = max(1, len(mutants) // args.limit)
        mutants = mutants[::step][: args.limit]
    sources = [transplant(original, m.source, inserts) for m in mutants]

    def task(source):
        if source is None:
            return {"status": "transplant_error", "records": [], "sites": [], "results": {}, "coverage": {}}
        return run_version(source, filename, spec["workload"], args.timeout)

    with ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
        payloads = list(pool.map(task, sources))
    run_seconds = time.perf_counter() - started

    log_lines = sorted({n.lineno for n in ast.walk(program.tree)
                        if is_log_call(n) and n.lineno in program.stmt_line})
    all_probe_lines = frozenset(p.line for p in probes)
    configs: dict[str, tuple[frozenset, frozenset, dict]] = {"K0": (frozenset(), frozenset(), {"k": 0})}
    for name, sequence in chosen.items():
        for k in KS:
            picked = sequence[:k]
            configs[f"{name}@{k}"] = (frozenset(p.line for p in picked), frozenset(),
                                      {"strategy": name, "k": k, "k_actual": len(picked)})
    for fraction in DENSITY:
        for seed in SEEDS:
            off = random.Random(1000 + seed).sample(log_lines, round(fraction * len(log_lines)))
            configs[f"density{int(fraction * 100)}_s{seed}"] = (
                frozenset(), frozenset(off), {"density_removed": fraction, "seed": seed})
    configs["all_probes"] = (all_probe_lines, frozenset(), {"k": len(probes)})

    index = SourceIndex(probed_program)
    n_requests = len(healthy["results"])
    ok = [i for i, p in enumerate(payloads) if p["status"] == "ok"]
    vis: dict[str, dict[str, bool]] = {}
    rankings: dict[str, dict[str, dict]] = {}
    cost: dict[str, float] = {}
    for cname, (enabled, disabled, _) in configs.items():
        h = mask(healthy, enabled, disabled)
        cost[cname] = (len(h["records"]) - len(no_probes["records"])) / n_requests
        vis[cname], rankings[cname] = {}, {}
        if model is not None:
            active = {c for c in original_log_calls if line_of_call.get(c) not in disabled}
            active |= {probe_call[p.pid] for p in probes if p.line in enabled and p.pid in probe_call}
            model.set_active_log_calls(active)
        for i in ok:
            mid = mutants[i].mid
            f = mask(payloads[i], enabled, disabled)
            vis[cname][mid] = f["records"] != h["records"]
            if cname == "all_probes":
                continue
            rankings[cname][mid] = {"M1s_text_seq": m1s_text_seq(h, f, index)["lines"]}
            if model is not None:
                rankings[cname][mid]["M2f_flow"] = m2_fsm(h, f, model, None)["lines"]
    if model is not None:
        model.set_active_log_calls(None)

    # ── scoring: labels are read only from here on ────────────────────────
    labels = {m.mid: m.label() for m in mutants}
    universe = program.universe
    function_of = {k: v for k, v in program.function_of.items() if k in universe}
    outputs_differ = {mutants[i].mid: payloads[i]["results"] != healthy["results"] for i in ok}
    main = [mutants[i].mid for i in ok if labels[mutants[i].mid]["cohort"] == "main"]
    set_visible = [m for m in main if vis["K0"][m]]
    set_nonequiv = [m for m in main if vis["K0"][m] or outputs_differ[m] or vis["all_probes"][m]]
    silent_wrong = [mutants[i].mid for i in ok if not vis["K0"][mutants[i].mid] and outputs_differ[mutants[i].mid]]
    methods = ["M1s_text_seq"] + (["M2f_flow"] if model is not None else [])
    wasted: dict = defaultdict(dict)
    for cname in rankings:
        for mid, per in rankings[cname].items():
            for method in methods:
                metrics = mutant_metrics(labels[mid], {"lines": per[method], "detected": bool(per[method])},
                                         universe, function_of)
                wasted[(cname, method)][mid] = (metrics["wasted"], metrics["exam"])

    rng = np.random.default_rng(0)
    rows = []
    for cname, (enabled, disabled, info) in configs.items():
        row = {"config": cname, **info, "extra_records_per_request": round(cost[cname], 2),
               "visible_share": float(np.mean([vis[cname][m] for m in vis[cname]])) if vis[cname] else float("nan"),
               "silent_wrong_now_visible": f"{sum(vis[cname][m] for m in silent_wrong)}/{len(silent_wrong)}"}
        if cname != "all_probes":
            for set_name, mids in (("visible_at_K0", set_visible), ("non_equivalent", set_nonequiv)):
                for method in methods:
                    values = [wasted[(cname, method)][m][0] for m in mids]
                    row[f"{set_name}:{method}:wasted"] = bootstrap(values, rng)
                    row[f"{set_name}:{method}:exam"] = bootstrap([wasted[(cname, method)][m][1] for m in mids], rng)
                    base = [wasted[("K0", method)][m][0] for m in mids]
                    row[f"{set_name}:{method}:delta_vs_K0"] = bootstrap(np.subtract(values, base), rng)
                    strategy, k = info.get("strategy"), info.get("k")
                    if strategy and not strategy.startswith("random"):
                        rand = np.mean([[wasted[(f"random_s{s}@{k}", method)][m][0] for m in mids] for s in SEEDS],
                                       axis=0)
                        row[f"{set_name}:{method}:delta_vs_random"] = bootstrap(np.subtract(values, rand), rng)
                if model is not None:
                    a = [wasted[(cname, "M2f_flow")][m][0] for m in mids]
                    b = [wasted[(cname, "M1s_text_seq")][m][0] for m in mids]
                    row[f"{set_name}:M2f-M1s"] = bootstrap(np.subtract(a, b), rng)
        rows.append(row)

    summary = {"subject": args.subject, "probes": len(probes), "mutants": len(mutants),
               "transplant_errors": sum(p["status"] == "transplant_error" for p in payloads),
               "run_status": dict(Counter(p["status"] for p in payloads)),
               "probes_keep_behaviour": same_as_original, "code_model": model is not None,
               "probe_calls_in_cpg": len(probe_call), "original_log_calls_in_cpg": len(original_log_calls),
               "chosen": {k: [p.line for p in v] for k, v in chosen.items()},
               "sets": {"visible_at_K0": len(set_visible), "non_equivalent": len(set_nonequiv),
                        "silent_wrong_output_at_K0": len(silent_wrong)},
               "run_seconds": round(run_seconds, 1), "total_seconds": round(time.perf_counter() - started, 1),
               "rows": rows}
    (out / "placement.json").write_text(json.dumps(summary, indent=1))
    text = render(summary, methods)
    (out / "placement.md").write_text(text)
    print(text)
    return 0


def render(s: dict, methods: list[str]) -> str:
    out = [f"## e27 log placement and density sweep: {s['subject']}", "",
           f"{s['probes']} candidate probes; {s['mutants']} mutants ({s['run_status']}); probed program with "
           f"no probe enabled gives the original logs and outputs: {s['probes_keep_behaviour']}; code model: "
           f"{s['code_model']} ({s['probe_calls_in_cpg']} probe and {s['original_log_calls_in_cpg']} original log "
           f"calls in the CPG). Sets (main cohort): visible at K=0 {s['sets']['visible_at_K0']}, non-equivalent "
           f"{s['sets']['non_equivalent']}; silent wrong output at K=0 (all cohorts): "
           f"{s['sets']['silent_wrong_output_at_K0']}. Wasted lines = statement lines read before the faulty one, "
           f"mean [95% bootstrap CI]; a mutant without a diverging log gets the chance rank.", ""]
    for set_name in ("visible_at_K0", "non_equivalent"):
        head = "| config | K | extra rec/req | visible | silent wrong -> visible | " + " | ".join(
            f"{m} wasted | {m} vs K0 | {m} vs random" for m in methods)
        if "M2f_flow" in methods:
            head += " | M2f - M1s |"
        else:
            head += " |"
        out += [f"### Mutant set `{set_name}`", "", head, "|" + "---|" * (head.count("|") - 1)]
        for row in s["rows"]:
            if row["config"] == "all_probes" or row["config"].startswith("density"):
                continue
            cells = [row["config"], str(row.get("k_actual", row.get("k", ""))), str(row["extra_records_per_request"]),
                     f"{row['visible_share']:.3f}", row["silent_wrong_now_visible"]]
            for m in methods:
                cells += [fmt(row[f"{set_name}:{m}:wasted"]), fmt(row[f"{set_name}:{m}:delta_vs_K0"]),
                          fmt(row.get(f"{set_name}:{m}:delta_vs_random", (float("nan"),) * 3))]
            if "M2f_flow" in methods:
                cells.append(fmt(row[f"{set_name}:M2f-M1s"]))
            out.append("| " + " | ".join(cells) + " |")
        out.append("")
    out += ["### Density sweep (original logs removed at random; set `visible_at_K0`)", "",
            "| config | visible | " + " | ".join(f"{m} wasted" for m in methods) +
            (" | M2f - M1s |" if "M2f_flow" in methods else " |"),
            "|---|---|" + "---|" * (len(methods) + ("M2f_flow" in methods))]
    for row in s["rows"]:
        if row["config"] == "K0" or row["config"].startswith("density"):
            cells = [row["config"], f"{row['visible_share']:.3f}"]
            cells += [fmt(row[f"visible_at_K0:{m}:wasted"]) for m in methods]
            if "M2f_flow" in methods:
                cells.append(fmt(row["visible_at_K0:M2f-M1s"]))
            out.append("| " + " | ".join(cells) + " |")
    out += ["", f"Probe lines chosen (first 10 per strategy): "
            + "; ".join(f"{k}: {v[:10]}" for k, v in s["chosen"].items()),
            f"Run time: {s['total_seconds']} s (program runs {s['run_seconds']} s)."]
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    raise SystemExit(main())
