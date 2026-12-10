"""e21: line-level fault localization from logs, with and without the code graph.

Question: given healthy and faulty logs of the same workload, does the team's
CPG-derived FSM/FLOW point to the faulty FUNCTION and LINE better than a text
diff of log templates? How many single-change faults do not show in the logs?

Pipeline per subject (all steps deterministic):
1. run the original program twice on the fixed workload (must be identical);
2. generate single-change mutants (mutate.py) with (function, line) labels;
3. run every mutant in a subprocess (runner.py) with the same requests;
4. mutants with unchanged logs are counted as silent and not localized;
5. every method (localize.py) ranks lines from (healthy logs, faulty logs, code
   artifacts); rankings.jsonl is written and closed;
6. only then labels.jsonl is written and score.py computes the metrics.

Usage:
  python -m research.lab.mutation.experiment --subject retryservice --out out/e21
  python -m research.lab.mutation.experiment --subject shopflow --dot cpg/shopflow/export.dot --out out/e21
"""

from __future__ import annotations

import argparse
import json
import signal
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from research.lab.mutation.mutate import Program, generate
from research.lab.mutation.localize import (SourceIndex, detection, false_alarms, healthy_acceptance,
                                            localize_all)

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
RUNNER = HERE / "runner.py"

SUBJECTS = {
    "retryservice": {
        "source": "services/retryservice/retry_service.py",
        "dot": "services/retryservice/export.dot",
        "targets": ["RetryService"],
        "workload": "retry",
        "module_constants": False,
    },
    "shopflow": {
        "source": "research/lab/mutation/subjects/shopflow.py",
        "dot": None,  # exported by Joern in the workflow; pass --dot
        "targets": ["Catalog", "Inventory", "Payments", "Shipping", "Gateway"],
        "workload": "shop",
        "module_constants": True,
    },
}


def run_version(source: str, filename: str, workload: str, timeout: float) -> dict:
    with tempfile.TemporaryDirectory() as tmp:
        program = Path(tmp) / "program.py"
        result = Path(tmp) / "result.json"
        program.write_text(source, encoding="utf-8")
        command = [sys.executable, "-I", str(RUNNER), "--source", str(program),
                   "--filename", filename, "--workload", workload, "--out", str(result)]
        try:
            done = subprocess.run(command, capture_output=True, text=True, timeout=timeout)
        except subprocess.TimeoutExpired:
            return {"status": "timeout", "records": [], "results": {}, "coverage": {}}
        if done.returncode != 0 or not result.is_file():
            return {"status": "runner_error", "error": done.stderr[-2000:],
                    "records": [], "results": {}, "coverage": {}}
        return json.loads(result.read_text(encoding="utf-8"))


def build_callsite_bank(model, seconds: int) -> dict:
    """Build the call-site-context FSMs with a time limit (their size is not known in advance)."""

    def stop(signum, frame):
        raise TimeoutError

    started = time.perf_counter()
    previous = signal.signal(signal.SIGALRM, stop)
    signal.alarm(seconds)
    try:
        bank = model.bank("callsite")
        result = {f.name: len(f.fsm.transitions) for f in bank}
    except TimeoutError:
        model.banks["callsite"] = []
        model.bank_errors["callsite"] = [f"not built: more than {seconds} s"]
        result = {"error": f"not built: more than {seconds} s"}
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, previous)
    result["build_seconds"] = round(time.perf_counter() - started, 1)
    return result


def spread(items: list, limit: int | None) -> list:
    """A deterministic subset that covers the whole list (every k-th item)."""
    if limit is None or len(items) <= limit:
        return items
    step = len(items) / limit
    return [items[int(i * step)] for i in range(limit)]


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="e21 mutation-fault localization lab")
    parser.add_argument("--subject", choices=sorted(SUBJECTS), required=True)
    parser.add_argument("--dot", type=Path, help="Joern DOT export (default: the subject's saved one)")
    parser.add_argument("--tag", default="", help="suffix of the output directory name")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--timeout", type=float, default=10.0, help="seconds per program run")
    parser.add_argument("--limit", type=int, help="run only this many mutants (smoke test)")
    parser.add_argument("--max-per-operator", type=int)
    parser.add_argument("--modes", default="team,fixed",
                        help="code-model modes: 'team' (pipeline as it is), 'fixed' (opt-in Python fixes)")
    parser.add_argument("--callsite-seconds", type=int, default=120,
                        help="time limit for building the call-site-context FSMs (M2c)")
    args = parser.parse_args(argv)

    started = time.perf_counter()
    spec = SUBJECTS[args.subject]
    source_path = (ROOT / spec["source"]).resolve()
    source = source_path.read_text(encoding="utf-8")
    program = Program(source, spec["targets"], module_constants=spec["module_constants"])
    out = args.out / (args.subject + (f"-{args.tag}" if args.tag else ""))
    out.mkdir(parents=True, exist_ok=True)
    filename = str(source_path)

    healthy = run_version(source, filename, spec["workload"], args.timeout)
    again = run_version(source, filename, spec["workload"], args.timeout)
    if healthy["status"] != "ok" or healthy["records"] != again["records"] or healthy["results"] != again["results"]:
        raise SystemExit(f"the original program is not deterministic or fails: {healthy.get('status')}")
    (out / "healthy.json").write_text(json.dumps(healthy))

    dot = args.dot or (ROOT / spec["dot"] if spec["dot"] else None)
    models = {}
    code_model_info = {"dot": str(dot) if dot else None, "available": False}
    if dot is not None and Path(dot).is_file():
        from research.lab.mutation.code_model import CodeModel
        code_model_info = {"dot": str(dot), "available": True, "modes": {}}
        for mode in [m for m in args.modes.split(",") if m]:
            models[mode] = CodeModel(Path(dot), program.stmt_line, mode=mode)
            info = models[mode].describe()
            info["fsm_callsite"] = build_callsite_bank(models[mode], args.callsite_seconds)
            code_model_info["modes"][mode] = info
    model = models.get("team") or next(iter(models.values()), None)
    healthy_fsm = {mode: {**healthy_acceptance(healthy, m), "false_alarms": false_alarms(healthy, m),
                          "callsite_accepted": healthy_acceptance(healthy, m, "callsite")["accepted"]}
                   for mode, m in models.items()}
    text_false_alarms = false_alarms(healthy)
    index = SourceIndex(program)

    mutants = spread(generate(program, args.subject, max_per_operator=args.max_per_operator), args.limit)
    print(f"[{args.subject}] {len(mutants)} mutants, {len(program.universe)} statement lines, "
          f"code model: {'yes' if model else 'NO'}", flush=True)

    def task(mutant):
        return run_version(mutant.source, filename, spec["workload"], args.timeout)

    with ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
        payloads = list(pool.map(task, mutants))
    run_seconds = time.perf_counter() - started

    # Localization: only logs, coverage (M4) and code artifacts. No labels here.
    outcomes = []
    method_seconds: dict[str, float] = {}
    with (out / "rankings.jsonl").open("w") as rankings, (out / "runs.jsonl").open("w") as runs:
        for mutant, payload in zip(mutants, payloads):
            visible = payload["status"] == "ok" and payload["records"] != healthy["records"]
            executed = sorted({program.stmt_line[line] for lines in payload.get("coverage", {}).values()
                               for line in lines if line in program.stmt_line})
            outcomes.append({"mid": mutant.mid, "status": payload["status"], "visible": visible,
                             "outputs_differ": payload.get("results") != healthy["results"],
                             "aborted_requests": len(payload.get("aborted", [])),
                             "executed_lines": executed})
            runs.write(json.dumps({"mid": mutant.mid, "status": payload["status"],
                                   "records": payload["records"], "results": payload["results"]}) + "\n")
            if not visible:
                continue
            methods = localize_all(mutant.mid, healthy, payload, program, index, models)
            for name, result in methods.items():
                method_seconds[name] = method_seconds.get(name, 0.0) + result["info"]["seconds"]
            outcomes[-1]["detection"] = {"text": detection(healthy, payload)}
            for mode, m in models.items():
                outcomes[-1]["detection"][mode] = detection(healthy, payload, m)
            rankings.write(json.dumps({"mid": mutant.mid, "methods": {
                name: {"lines": {str(k): v for k, v in r["lines"].items()}, "detected": r["detected"],
                       "info": r["info"]} for name, r in methods.items()}}) + "\n")
    # Rankings are saved and closed. Now the labels.
    with (out / "outcomes.jsonl").open("w") as handle:
        for row in outcomes:
            handle.write(json.dumps(row) + "\n")
    with (out / "labels.jsonl").open("w") as handle:
        for mutant in mutants:
            handle.write(json.dumps(mutant.label()) + "\n")
    meta = {"subject": args.subject, "source": spec["source"], "universe": program.universe,
            "function_of": {str(k): v for k, v in program.function_of.items() if k in program.universe},
            "code_model": code_model_info, "healthy_fsm": healthy_fsm,
            "healthy_requests": len({r["rid"] for r in healthy["records"]}),
            "healthy_records": len(healthy["records"]),
            "healthy_line_coverage": len({program.stmt_line[l] for ls in healthy["coverage"].values()
                                          for l in ls if l in program.stmt_line}),
            "run_seconds": round(run_seconds, 1), "total_seconds": round(time.perf_counter() - started, 1),
            "method_seconds": {k: round(v, 2) for k, v in method_seconds.items()}}
    (out / "meta.json").write_text(json.dumps(meta, indent=1))

    from research.lab.mutation.score import score_dir
    summary = score_dir(out)
    visible = [o for o in outcomes if o["visible"]]
    n_req = text_false_alarms["requests"]
    lines = ["", "### Detection without a paired healthy run of the same request", "",
             "Detected = at least one faulty request is flagged. FSM: the request is not fully accepted "
             "while its healthy run is accepted (column 'flagged'), or simply not accepted (column 'rejected', "
             "no healthy run used). Text: a template or bigram never seen in the healthy runs of other "
             "requests. False alarms: healthy requests flagged (leave the request out for text).", "",
             "| detector | visible mutants detected | false alarms on healthy requests |", "|---|---|---|",
             f"| M1u text unpaired | {sum(o['detection']['text']['text_unpaired_flagged'] > 0 for o in visible)}"
             f"/{len(visible)} | {text_false_alarms['text_unpaired']}/{n_req} |"]
    for mode in models:
        fa = healthy_fsm[mode]["false_alarms"]["fsm"]
        lines.append(f"| FSM {mode}, flagged | {sum(o['detection'][mode]['fsm_flagged'] > 0 for o in visible)}"
                     f"/{len(visible)} | {fa}/{n_req} |")
        lines.append(f"| FSM {mode}, rejected | {sum(o['detection'][mode]['fsm_rejected'] > 0 for o in visible)}"
                     f"/{len(visible)} | {fa}/{n_req} |")
    extra = "\n".join(lines) + (
        f"\n\nHealthy-run statement coverage: {meta['healthy_line_coverage']}/{len(program.universe)}. "
        f"Run time: {meta['total_seconds']} s (setup and all program runs: {meta['run_seconds']} s); "
        f"localization seconds per method: {meta['method_seconds']}.\n")
    if models:
        from research.lab.mutation.diagnose import diagnose, render as render_diagnosis
        for mode, m in models.items():
            diagnosis = diagnose(program, m, healthy)
            (out / f"fsm_diagnosis_{mode}.json").write_text(json.dumps(diagnosis, indent=1))
            extra += "\n" + render_diagnosis(diagnosis, mode)
    (out / "summary.md").write_text((out / "summary.md").read_text() + extra)
    print((out / "summary.md").read_text())
    del summary
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
