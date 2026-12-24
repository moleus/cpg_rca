"""Compare the automaton written by the builder with traces recorded from real runs.

usage: python check.py <source dir> <builder output dir> <traces dir> <result.json>
"""
import ast
import json
import sys
from collections import defaultdict
from pathlib import Path

source, output, traces_dir, result_path = map(Path, sys.argv[1:5])
sys.path.insert(0, str(source))
from src.online.trie_matcher import normalize_text  # noqa: E402

# The acceptance class of the project's own evaluation, taken verbatim without
# importing the rest of that module (it pulls in the baseline learners).
run_py = (source / "eval/comparison/run.py").read_text(encoding="utf-8")
cls = next(n for n in ast.parse(run_py).body if isinstance(n, ast.ClassDef) and n.name == "CpgRcaModel")
scope = {"defaultdict": defaultdict}
exec("from __future__ import annotations\n" + ast.get_source_segment(run_py, cls), scope)
Model = scope["CpgRcaModel"]


def norm(message):
    value = normalize_text(message)
    return " ".join(value) if isinstance(value, list) else value


def read_traces(path):
    traces = []
    for line in path.read_text().splitlines():
        if line.startswith("### "):
            traces.append([])
        elif line.startswith(("INFO ", "WARN ")):
            traces[-1].append(line.split(" ", 1)[1].lstrip("- ").strip())
    return sorted({tuple(t) for t in traces})


def pairs_of(traces):
    return {pair for t in traces for pair in zip(("^",) + t, t + ("$",))}


def pairs_of_model(model):
    name = lambda t: t["template"].replace("<*>", "").strip()
    out = defaultdict(list)
    for t in model.transitions:
        out[t["source_segment_id"]].append(t)
    pairs = {("^", name(t)) for s in model.start_states for t in out[s]}
    for t in model.transitions:
        target = t["target_segment_id"]
        pairs |= {(name(t), name(n)) for n in out[target]}
        if target in model.terminal_states:
            pairs.add((name(t), "$"))
    if model.start_states & model.terminal_states:
        pairs.add(("^", "$"))
    return pairs


def words(model, alphabet, limit):
    frontier = [()]
    accepted = []
    for _ in range(limit):
        frontier = [w + (a,) for w in frontier for a in alphabet
                    if model.check(list(w + (a,)))[2] in ("", "not_terminal_state")]
        accepted += [w for w in frontier if model.check(list(w))[0]]
    return accepted


results = []
for program in sorted(p.name for p in traces_dir.glob("*.txt")):
    program = program[:-4]
    real = read_traces(traces_dir / f"{program}.txt")
    index = json.loads((output / program / "index.json").read_text())
    rows = [r for r in index if r["entrypoint"] == "run"]
    if len(rows) != 1 or rows[0]["status"] != "ok":
        results.append({"program": program, "error": index})
        continue
    fsm = json.loads((output / program / rows[0]["fsm_file"]).read_text())
    flow = json.loads((output / program / rows[0]["flow_file"]).read_text())
    model = Model(fsm, norm)
    alphabet = sorted({m for t in real for m in t})
    checked = [{"trace": " ".join(t), "accepted": model.check(list(t))[0], "reason": model.check(list(t))[2]} for t in real]
    produced = {" ".join(t) for t in real}
    results.append({
        "program": program,
        "templates": model.templates,
        "states": len(fsm["states"]),
        "transitions": len(fsm["transitions"]),
        "real": checked,
        "lost_pairs": sorted(pairs_of(real) - pairs_of_model(model)),
        "extra_pairs": sorted(pairs_of_model(model) - pairs_of(real)),
        "accepted_not_produced": [" ".join(w) for w in words(model, alphabet, 6) if " ".join(w) not in produced][:6],
        "warnings": fsm["warnings"],
        "flow_summary": flow["summary"],
    })

result_path.write_text(json.dumps(results, indent=1))
for r in results:
    if "error" in r:
        print(f"== {r['program']}: ERROR {r['error']}")
        continue
    bad = [c for c in r["real"] if not c["accepted"]]
    print(f"== {r['program']}: real {len(r['real'])}, rejected {len(bad)}; states {r['states']}, transitions {r['transitions']}")
    for c in r["real"]:
        print(f"   {'ok      ' if c['accepted'] else 'REJECTED'} {c['trace']}  {c['reason']}")
    print(f"   lost pairs: {r['lost_pairs']}")
    print(f"   extra pairs: {r['extra_pairs']}")
    print(f"   accepted but not produced: {r['accepted_not_produced']}")
    print(f"   warnings: {r['warnings']}")
