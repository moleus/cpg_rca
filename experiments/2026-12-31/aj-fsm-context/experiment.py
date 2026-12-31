"""Reproduce the aggregate report. Optionally emit exact synthetic languages."""
import argparse
import hashlib
from collections import Counter
import itertools
import json
from pathlib import Path

from model import BUDGET, DEPTH, LIMIT, cases, cfg, match, projected, pushdown, reference
from pinned import PINS, extract_all, fixture_for

CONTROL = "separated-1-0-log"
HERE = Path(__file__).resolve().parent


def compare(expected, accepted):
    return {
        "extra": sorted(accepted - expected),
        "missing": sorted(expected - accepted),
        "accepted": sorted(accepted),
    }


def check(case, measured, explore):
    ref = reference(case)
    graph = pushdown(case.program)
    machines = {}
    for mode, data in measured.items():
        data = data.copy()
        accepted = set(data.pop("accepted"))
        machines[mode] = {**data, **compare(ref, accepted)}
    # Define a query panel independently of quotient errors. These are *not*
    # exhaustive negatives, except for the length <= 6 part of the old MRE.
    panel = ref.union(*(set(m["accepted"]) for m in machines.values()))
    if case.name == CONTROL:
        panel.update("".join(w) for n in range(7) for w in itertools.product("ABDX", repeat=n))
    for k in (None, 0, 1, 2):
        words, stats = projected(graph, case.limit, k)
        machines["stack" if k is None else f"k{k}"] = {**stats, **compare(ref, words)}
        if not ref <= words or (k is None and words != ref):
            raise AssertionError((case.name, k))
    if machines["up"]["accepted"] != machines["lab"]["accepted"]:
        raise AssertionError(f"legacy language drift for {case.name}")

    flow, catalog = fixture_for(case.program)
    compiled = cfg(case.program)
    checks = {}
    for label in ("probe", "lazy"):
        yes, unknown = set(), set()
        sizes = []
        for word in sorted(panel):
            if label == "probe":
                verdict, _, reasons, states = explore(flow, catalog, word, max_depth=DEPTH)
                if set(reasons) - {"recursive_call"}:
                    raise AssertionError((label, case.name, reasons))
            else:
                verdict, states = match(compiled, word)
            sizes.append(states)
            if verdict == "possible":
                yes.add(word)
            elif verdict == "unknown":
                unknown.add(word)
            elif verdict != "impossible":
                raise ValueError(verdict)
        if yes - ref or ref - yes - unknown or (label == "lazy" and unknown):
            raise AssertionError((label, case.name, yes - ref, ref - yes - unknown, unknown))
        checks[label] = {
            "possible": sorted(yes), "unknown_valid": sorted(unknown & ref),
            "unknown_invalid": sorted(unknown - ref), "impossible": sorted(panel - unknown - yes),
            "peak_visited": max(sizes), "sum_visited": sum(sizes),
        }
    return {"case": case.name, "group": case.group, "program": case.program, "limit": case.limit,
            "reference": sorted(ref), "models": machines, "query": checks}


def summarize(rows):
    summary = {"programs": len(rows), "valid": sum(len(r["reference"]) for r in rows),
               "models": {}, "query": {}}
    for model in rows[0]["models"]:
        values = [r["models"][model] for r in rows]
        metrics = Counter()
        for v in values:
            metrics.update({k: len(v[k]) for k in ("extra", "missing", "accepted")})
            metrics["exact"] += not v["extra"] and not v["missing"]
            metrics["with_extra"] += bool(v["extra"])
            metrics["with_missing"] += bool(v["missing"])
            metrics["both"] += bool(v["extra"] and v["missing"])
            metrics.update({k: n for k, n in v.items() if isinstance(n, int)})
        metrics["peak_states"] = max(v["states"] for v in values)
        metrics["peak_pairs"] = max(v["pairs"] for v in values)
        summary["models"][model] = dict(metrics)
    for model in rows[0]["query"]:
        values = [r["query"][model] for r in rows]
        counts = {k: sum(len(v[k]) for v in values)
                  for k in ("possible", "unknown_valid", "unknown_invalid", "impossible")}
        summary["query"][model] = {**counts, "queries": sum(counts.values()),
                                   "peak_visited": max(v["peak_visited"] for v in values),
                                   "sum_visited": sum(v["sum_visited"] for v in values)}
    return summary


def run(repo):
    raw, explore, prior, original_flow, shrink = extract_all(repo)
    rows = [check(c, raw[c.name], explore) for c in cases()]
    control = next(r for r in rows if r["case"] == CONTROL)
    if control["reference"] != [prior] or prior != "AXBXD":
        raise AssertionError("MRE control changed")
    old = Counter()
    for word in itertools.chain.from_iterable(itertools.product("ABDX", repeat=n) for n in range(7)):
        verdict = explore(original_flow, "ABDX", word)[0]
        if verdict != ("possible" if "".join(word) == prior else "impossible"):
            raise AssertionError((word, verdict))
        old[verdict] += 1
    summary = {
        "mre_subsequences": shrink,
        "detail_sha256": hashlib.sha256(details(rows).encode()).hexdigest(),
        "order_variants_checked_per_case": 3,
        "sources": PINS, "depth": DEPTH, "pair_budget": BUDGET, "default_limit": LIMIT,
        "original_probe_fixture_le6": dict(old),
        "control_le6": {k: [w for w in m["accepted"] if len(w) <= 6]
                        for k, m in control["models"].items()},
        "groups": {g: summarize([r for r in rows if r["group"] == g])
                   for g in ("grid", "recursive", "scale")},
        "grid_by_shape": {shape: grid_slice(rows, lambda r: r["case"].startswith(shape))
                          for shape in ("one", "adjacent", "separated", "fork")},
        "grid_all_arms_end_in_caller_log": grid_slice(rows, lambda r: r["case"].split("-")[1] == "1"),
        "scaling": {r["case"]: scale_row(r) for r in rows if r["group"] == "scale"},
    }
    return summary, rows


def grid_slice(rows, include):
    summary = summarize([r for r in rows if r["group"] == "grid" and include(r)])
    return {"programs": summary["programs"], "valid": summary["valid"],
            **{name: {k: summary["models"][name][k]
                      for k in ("extra", "missing", "exact", "recursion_warning")}
               for name in ("up", "up_native", "root_only", "context")}}


def scale_row(row):
    summary = summarize([row])
    return {"valid": summary["valid"], "lazy": summary["query"]["lazy"],
            **{name: {k: summary["models"][name][k] for k in ("extra", "states", "edges")}
               for name in ("up", "context", "k1", "k2", "stack")}}


def details(rows):
    return "".join(json.dumps(r, sort_keys=True) + "\n" for r in rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path.cwd(), help="Git repo with pinned objects")
    parser.add_argument("--pins", action="store_true")
    parser.add_argument("--detail", type=Path, help="write all per-program words as JSONL")
    parser.add_argument("--check", action="store_true", help="compare aggregates to results.json")
    args = parser.parse_args()
    if args.pins:
        print(*PINS.values())
        return
    summary, rows = run(args.repo)
    output = json.dumps(summary, indent=2, sort_keys=True) + "\n"
    if args.check and output != (HERE / "results.json").read_text():
        raise SystemExit("aggregate drift")
    if args.detail:
        args.detail.write_text(details(rows))
    print(output, end="")


if __name__ == "__main__":
    main()
