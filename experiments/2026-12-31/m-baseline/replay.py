"""Generate and execute the local synthetic fixtures. Never executes supplied FLOW data."""

import argparse
import ast
import json
from pathlib import Path
from statistics import mean

from rank import K, predict

HERE = Path(__file__).resolve().parent
SOURCE = (HERE / "workloads.py").read_text(encoding="utf-8")
MODES = ("full", "no_stack")
ARMS = ("flat", "field", "exact", "calls")
KINDS = ("direct", "delayed", "wrong")
# One input, expected healthy result and short, shared report per operation.
# Each replacement changes one method. Last column is the expected exception site.
PLANS = {
    "Parcels.pack": (
        (10, "2/fragile"), 4, "Spare carton count for mixed parcels",
        [('split("/")', 'split("-")', "read_tier"),
         ("2: 4", "2: 0", "cartons"),
         ("count + 1", "count - 1", None)]),
    "Receipts.preview": (
        ("May|order|250",), "EUR 2.50", "Amount and currency on purchase receipts",
        [("int(row[ix])", "int(row[ix-1])", "amount"),
         ("return 2\n", "return 3\n", "amount"),
         ("value / 100", "value / 10", None)]),
    "Clock.duration": (
        ("08:00", "09:25"), 5100, "Duration in seconds for same day booking",
        [('split(":")', 'split(".")', "minutes"),
         ("return b - a", "return a - b", "check"),
         ("elapsed * 60", "elapsed * 6", None)]),
    "Catalog.lookup": (
        (" CAFÉ ".encode(),), "ESPRESSO", "Product display for mixed case aliases",
        [('decode("utf8")', 'decode("ascii")', "decode"),
         ("text.strip().lower()", "text.lower()", "get_item"),
         ("item.upper()", "item.lower()", None)]),
}


def fixture_flow(source):
    """Project this small, single-dispatch example into the consumed FLOW subset."""
    methods = {}
    for cls in ast.parse(source).body:
        if isinstance(cls, ast.ClassDef):
            for fn in cls.body:
                name = f"{cls.name}.{fn.name}"
                nodes = []
                for stmt in fn.body:
                    callees = sorted({f"{cls.name}.{n.func.attr}" for n in ast.walk(stmt)
                                      if isinstance(n, ast.Call) and
                                      isinstance(n.func, ast.Attribute) and
                                      isinstance(n.func.value, ast.Name) and n.func.value.id == "self"})
                    nodes.append({"code": ast.unparse(stmt), "internal_callee_full_names": callees})
                methods[name] = {"method_node_id": str(len(methods)), "nodes": nodes}
    return {"methods": methods}


def execute(source, operation, args):
    # Only the bundled fixture and fixed literal substitutions are executed.
    scope = {}
    exec(compile(source, "workloads.py", "exec"), scope)
    cls, function = operation.split(".")
    logs, frames = [], []
    try:
        value = getattr(scope[cls](), function)(*args, logs)
    except Exception as exc:
        value = None
        logs.append(type(exc).__name__ + " " + str(exc))
        tb = exc.__traceback__
        while tb:
            if tb.tb_frame.f_globals is scope:
                frames.append(tb.tb_frame.f_code.co_qualname)
            tb = tb.tb_next
        frames.reverse()
    return value, logs, frames


def observation(title, logs, frames):
    # Logical times. All captured messages and the traceback are available at step 1.
    items = [("log", line) for line in logs] + [("frame", name) for name in frames]
    events = [dict(kind=kind, at=1, text=text) for kind, text in items]
    events.append(dict(kind="title", at=2, text=title))
    return dict(snapshot_at=0, cutoff=2, events=events)


def prepare():
    base = fixture_flow(SOURCE)["methods"]
    assert len(base) == 20
    cases, oracle = [], []
    for op, (args, expected, title, edits) in PLANS.items():
        assert execute(SOURCE, op, args) == (expected, [], [])
        for kind, (old, new, site) in zip(KINDS, edits, strict=True):
            assert SOURCE.count(old) == 1
            broken = SOURCE.replace(old, new)
            flow = fixture_flow(broken)
            value, logs, frames = execute(broken, op, args)
            assert value != expected
            if site:
                assert frames == [op.split(".")[0] + "." + site, op] and logs
            else:
                assert not logs and not frames and value is not None
            assert flow["methods"].keys() == base.keys()
            cases.append((flow, observation(title, logs, frames)))
            oracle.append((op, kind, frames))
    return cases, oracle


def predict_both(flow, report):
    restricted = {**report, "events": [x for x in report["events"] if x["kind"] != "frame"]}
    return {mode: predict([flow], query, controls=True)
            for mode, query in zip(MODES, (report, restricted))}


def position(result, name):
    return result["top"].index(name) + 1 if name in result["top"] else 0


def summarize(rows, arm):
    ranks = [r["ranks"][arm] for r in rows]
    return {"hit1": ranks.count(1), "hit3": sum(bool(r) for r in ranks),
            "mrr3": round(mean(1 / r if r else 0 for r in ranks), 6),
            "boundary_ties": sum(arm in r["boundary"] for r in rows)}


def paired(rows, arm, base):
    deltas = [int(bool(r["ranks"][arm])) - int(bool(r["ranks"][base])) for r in rows]
    return {"wins": deltas.count(1), "losses": deltas.count(-1), "ties": deltas.count(0)}


def score(cases, predictions, oracle):
    base = fixture_flow(SOURCE)["methods"]
    results = {}
    for mode in MODES:
        rows = []
        for (flow, _), views, (op, kind, frames) in zip(cases, predictions, oracle, strict=True):
            # Ground truth is derived from the clean-versus-broken difference only here.
            target, = [name for name in base if base[name] != flow["methods"][name]]
            assert (kind == "direct") == (target in frames)
            pred = views[mode]
            assert all(len(v["top"]) in (0, K) for v in pred.values())
            assert all(pred[m]["top"][:1] == pred["exact"]["top"][:1]
                       for m in pred if m == "calls" or m.startswith("shift_"))
            ranks = {arm: position(result, target) for arm, result in pred.items()}
            rows.append({"operation": op, "kind": kind, "target": target,
                         "ranks": ranks, "boundary": [m for m in ARMS if pred[m]["tie_at_k"]]})
        totals = {m: summarize(rows, m) for m in ARMS}
        pairs = {f"{m}_vs_{b}": paired(rows, m, b) for b, m in zip(ARMS, ARMS[1:])}
        shifts = [summarize(rows, f"shift_{s}")["hit3"] for s in range(1, len(base))]
        for r in rows:
            r["shift_hits"] = sum(bool(r["ranks"].pop(f"shift_{s}")) for s in range(1, len(base)))
        results[mode] = {"summary": totals, "paired_hit3": pairs,
                         "shifted_hit3_counts": shifts, "cases": rows}
    return results


def write_metrics(directory, predictions, results):
    """Emit the repo eval/metrics.py format only after predictions have been made."""
    directory.mkdir(parents=True)
    for mode in MODES:
        for arm in ARMS:
            records = {str(i): {"prediction": views[mode][arm]["top"],
                                "ground_truth": [results[mode]["cases"][i]["target"]]}
                       for i, views in enumerate(predictions)}
            path = directory / f"{mode}-{arm}.json"
            path.write_text(json.dumps(records, indent=2) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="compare with results.json")
    parser.add_argument("--example", type=Path, help="write the first synthetic input to a new folder")
    parser.add_argument("--metrics-dir", type=Path, help="export bounded lists for eval/metrics.py")
    args = parser.parse_args()
    if not __debug__:
        raise RuntimeError("Run without -O so the fixture checks are active")
    cases, oracle = prepare()
    predictions = [predict_both(flow, report) for flow, report in cases]
    results = score(cases, predictions, oracle)
    if args.metrics_dir:
        write_metrics(args.metrics_dir, predictions, results)
    if args.example:
        args.example.mkdir(parents=True)
        for file, payload in zip(("sample.flow.json", "report.json"), cases[0]):
            (args.example / file).write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    if args.check:
        assert results == json.loads((HERE / "results.json").read_text(encoding="utf-8"))
        print("Reproduced 12 mutations, 4 healthy controls and 2 evidence views.")
    else:
        print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
