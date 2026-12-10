"""Score saved rankings against mutant labels (run only after rankings.jsonl is closed).

Tie-aware metrics. For a truth item with score s: g = number of items with a
higher score, e = number of items with score s (the truth included); unscored
items share the lowest score.
  expected rank   = g + (e + 1) / 2
  Top-k           = min(1, max(0, (k - g) / e))   (chance that a random tie order puts it in the top k)
  wasted effort   = expected rank - 1             (statement lines read before the faulty one)
  EXAM            = expected rank / N             (N = statement lines of the target code)
Intervals: percentile bootstrap over mutants (2000 resamples, fixed seed).
"""

from __future__ import annotations

import argparse
import json
import math
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

BOOT = 2000
SEED = 0
REFERENCE = "M1s_text_seq"
PAIRS = [
    # does the code graph help (paired healthy run available)?
    ("team:M2f_flow", "M1s_text_seq"), ("fixed:M2f_flow", "M1s_text_seq"),
    # does the FSM order help once the automaton is correct?
    ("fixed:M2_fsm", "fixed:M2f_flow"), ("fixed:M2_fsm", "fixed:M3_fsm_perm"), ("fixed:M2_fsm", "team:M2_fsm"),
    ("team:M2_fsm", "team:M2f_flow"), ("fixed:M2c_fsm_ctx", "fixed:M2_fsm"),
    # controls
    ("fixed:M2f_flow", "fixed:M3b_site_perm"),
    # no paired healthy run (production setting)
    ("fixed:M5_fsm_reject", "M1u_text_unpaired"), ("fixed:M5_fsm_reject", "fixed:M2u_flow_unpaired"),
    ("fixed:M2u_flow_unpaired", "M1u_text_unpaired"), ("fixed:M5_fsm_reject", "team:M5_fsm_reject"),
    ("M1s_text_seq", "M1_text_bag"), ("M4_sbfl", "fixed:M2_fsm"),
]
OPERATOR_METHODS = ("M1s_text_seq", "M1u_text_unpaired", "team:M2f_flow", "fixed:M2f_flow", "fixed:M2_fsm",
                    "fixed:M3_fsm_perm", "fixed:M5_fsm_reject", "M4_sbfl")


def tie_rank(scores: dict, items: list, truth) -> tuple[float, int, int]:
    low = -math.inf
    value = scores.get(truth, low)
    greater = sum(1 for item in items if scores.get(item, low) > value)
    equal = sum(1 for item in items if scores.get(item, low) == value)
    return greater + (equal + 1) / 2, greater, equal


def top_k(greater: int, equal: int, k: int) -> float:
    return min(1.0, max(0.0, (k - greater) / equal))


def mutant_metrics(label: dict, ranking: dict, universe: list[int], function_of: dict[int, str]) -> dict:
    line_scores = {int(k): v for k, v in ranking["lines"].items()}
    functions = sorted(set(function_of.values()))
    function_scores: dict[str, float] = {}
    for line, score in line_scores.items():
        name = function_of.get(line)
        if name is not None:
            function_scores[name] = max(function_scores.get(name, -math.inf), score)
    f_rank, f_g, f_e = tie_rank(function_scores, functions, label["function"])
    l_rank, l_g, l_e = tie_rank(line_scores, universe, label["line"])
    return {
        "detected": float(bool(ranking["detected"])),
        "fn_top1": top_k(f_g, f_e, 1), "fn_top3": top_k(f_g, f_e, 3), "fn_top5": top_k(f_g, f_e, 5),
        "fn_rank": f_rank,
        "line_top1": top_k(l_g, l_e, 1), "line_top5": top_k(l_g, l_e, 5), "line_top10": top_k(l_g, l_e, 10),
        "wasted": l_rank - 1, "exam": l_rank / len(universe),
    }


def bootstrap(values: np.ndarray, rng: np.random.Generator) -> tuple[float, float, float]:
    if len(values) == 0:
        return (float("nan"),) * 3
    index = rng.integers(0, len(values), size=(BOOT, len(values)))
    means = values[index].mean(axis=1)
    return float(values.mean()), float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))


def score_dir(out: Path) -> dict:
    meta = json.loads((out / "meta.json").read_text())
    universe = meta["universe"]
    function_of = {int(k): v for k, v in meta["function_of"].items()}
    rankings = {}
    with (out / "rankings.jsonl").open() as handle:
        for line in handle:
            row = json.loads(line)
            rankings[row["mid"]] = row["methods"]
    labels = {}
    with (out / "labels.jsonl").open() as handle:
        for line in handle:
            row = json.loads(line)
            labels[row["mid"]] = row
    outcomes = {}
    with (out / "outcomes.jsonl").open() as handle:
        for line in handle:
            row = json.loads(line)
            outcomes[row["mid"]] = row

    # Visibility of faults in logs (uses labels: was the mutated line executed?).
    visibility: dict = defaultdict(Counter)
    for mid, label in labels.items():
        o = outcomes[mid]
        if o["status"] != "ok":
            kind = o["status"]
        elif o["visible"]:
            kind = "visible"
        elif not label["import_time"] and label["line"] not in set(o["executed_lines"]):
            kind = "silent_not_executed"
        elif o["outputs_differ"]:
            kind = "silent_wrong_output"
        else:
            kind = "silent_same_output"
        for key in ("all", f"cohort={label['cohort']}", f"op={label['operator']}"):
            visibility[key][kind] += 1

    rows = []
    for mid, methods in sorted(rankings.items()):
        label = labels[mid]
        for method, ranking in methods.items():
            row = {"mid": mid, "method": method, "operator": label["operator"],
                   "cohort": label["cohort"], "function": label["function"], "line": label["line"]}
            row.update(mutant_metrics(label, ranking, universe, function_of))
            rows.append(row)

    rng = np.random.default_rng(SEED)
    metrics = ["detected", "fn_top1", "fn_top3", "fn_top5", "fn_rank", "line_top1", "line_top5",
               "line_top10", "wasted", "exam"]
    summary: dict = {"subject": meta["subject"], "universe_lines": len(universe),
                     "functions": len(set(function_of.values())), "mutants": len(labels),
                     "visibility": {k: dict(v) for k, v in sorted(visibility.items())},
                     "code_model": meta.get("code_model"), "healthy_fsm": meta.get("healthy_fsm"),
                     "cohorts": {}}
    for cohort in ("main", "log"):
        selected = [r for r in rows if r["cohort"] == cohort]
        methods = sorted({r["method"] for r in selected})
        block: dict = {"n_mutants": len({r["mid"] for r in selected}), "methods": {}, "paired": {},
                       "by_operator": {}}
        for method in methods:
            subset = [r for r in selected if r["method"] == method]
            block["methods"][method] = {
                m: bootstrap(np.array([r[m] for r in subset], dtype=float), rng) for m in metrics}
        by_mid = defaultdict(dict)
        for r in selected:
            by_mid[r["mid"]][r["method"]] = r
        for a, b in PAIRS:
            mids = [m for m, v in by_mid.items() if a in v and b in v]
            if not mids:
                continue
            block["paired"][f"{a} - {b}"] = {
                m: bootstrap(np.array([by_mid[x][a][m] - by_mid[x][b][m] for x in mids], dtype=float), rng)
                for m in ("fn_top1", "fn_top5", "exam")}
        for operator in sorted({r["operator"] for r in selected}):
            block["by_operator"][operator] = {}
            for method in methods:
                subset = [r for r in selected if r["operator"] == operator and r["method"] == method]
                if subset:
                    block["by_operator"][operator][method] = {
                        "n": len(subset),
                        "fn_top1": float(np.mean([r["fn_top1"] for r in subset])),
                        "fn_top5": float(np.mean([r["fn_top5"] for r in subset])),
                        "exam": float(np.mean([r["exam"] for r in subset])),
                    }
        summary["cohorts"][cohort] = block
    (out / "summary.json").write_text(json.dumps(summary, indent=1))
    with (out / "per_mutant_method.jsonl").open("w") as handle:
        for r in rows:
            handle.write(json.dumps(r) + "\n")
    (out / "summary.md").write_text(render(summary))
    return summary


def _fmt(triple, digits=3):
    mean, low, high = triple
    if mean != mean:  # NaN
        return "n/a"
    return f"{mean:.{digits}f} [{low:.{digits}f}, {high:.{digits}f}]"


def render(summary: dict) -> str:
    out = [f"## e21 mutation lab: {summary['subject']}", "",
           f"Target code: {summary['universe_lines']} statement lines in {summary['functions']} functions; "
           f"{summary['mutants']} mutants.", ""]
    code = summary.get("code_model") or {}
    if not code.get("available"):
        out += [f"Code model: NOT available (DOT: {code.get('dot')}); model methods are not run.", ""]
    healthy_by_mode = summary.get("healthy_fsm") or {}
    for mode, info in (code.get("modes") or {}).items():
        legacy = info.get("fsm_legacy", {})
        h = healthy_by_mode.get(mode, {})
        out += [f"Mode `{mode}`: {info.get('templates')} log templates, {len(legacy)} FSMs "
                f"(largest {max((v['transitions'] for v in legacy.values()), default=0)} transitions), "
                f"call-site FSMs built in {info.get('fsm_callsite', {}).get('build_seconds')} s. Healthy run: "
                f"{h.get('accepted')}/{h.get('requests')} requests fully accepted; {h.get('records_matched')}/"
                f"{h.get('records')} log records matched to a CPG log site, {h.get('records_unique_site')} to "
                f"exactly one; call-site-context FSM accepts {h.get('callsite_accepted')}/{h.get('requests')}.", ""]
    out += ["### Visibility of faults in logs", "",
            "| group | visible | silent, not executed | silent, wrong output | silent, same output | crash/timeout |",
            "|---|---|---|---|---|---|"]
    for key, counts in summary["visibility"].items():
        bad = sum(v for k, v in counts.items() if k not in
                  ("visible", "silent_not_executed", "silent_wrong_output", "silent_same_output"))
        out.append(f"| {key} | {counts.get('visible', 0)} | {counts.get('silent_not_executed', 0)} | "
                   f"{counts.get('silent_wrong_output', 0)} | {counts.get('silent_same_output', 0)} | {bad} |")
    for cohort, block in summary["cohorts"].items():
        out += ["", f"### Cohort `{cohort}` ({block['n_mutants']} log-visible mutants), mean [95% bootstrap CI]", "",
                "| method | detected | fn Top-1 | fn Top-3 | fn Top-5 | fn mean rank | line Top-5 | wasted lines | EXAM |",
                "|---|---|---|---|---|---|---|---|---|"]
        for method, m in block["methods"].items():
            out.append(f"| {method} | {_fmt(m['detected'], 2)} | {_fmt(m['fn_top1'])} | {_fmt(m['fn_top3'])} | "
                       f"{_fmt(m['fn_top5'])} | {_fmt(m['fn_rank'], 2)} | {_fmt(m['line_top5'])} | "
                       f"{_fmt(m['wasted'], 1)} | {_fmt(m['exam'])} |")
        if block["paired"]:
            out += ["", "Paired differences (A - B):", "", "| A - B | fn Top-1 | fn Top-5 | EXAM |", "|---|---|---|---|"]
            for pair, m in block["paired"].items():
                out.append(f"| {pair} | {_fmt(m['fn_top1'])} | {_fmt(m['fn_top5'])} | {_fmt(m['exam'])} |")
        if block["by_operator"]:
            methods = [m for m in OPERATOR_METHODS if m in block["methods"]]
            out += ["", "Per operator: fn Top-1 / EXAM", "",
                    "| operator | n | " + " | ".join(methods) + " |", "|---|---|" + "---|" * len(methods)]
            for operator, per in block["by_operator"].items():
                n = next(iter(per.values()))["n"]
                cells = [f"{per[m]['fn_top1']:.2f} / {per[m]['exam']:.2f}" if m in per else "-" for m in methods]
                out.append(f"| {operator} | {n} | " + " | ".join(cells) + " |")
    return "\n".join(out) + "\n"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("out", type=Path, help="output directory of one subject run")
    args = parser.parse_args(argv)
    print(render(score_dir(args.out)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
