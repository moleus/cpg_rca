"""Replay the four count probes and rank method-entry interactions."""

import argparse
from fractions import Fraction
import json
from pathlib import Path
import time

from coverage_replay import ROUNDS, command, digest, load_probe, rank, read_result

PROCESSOR = "org/opensearch/search/aggregations/BucketCollectorProcessor"
DEFERRER = "org/opensearch/search/aggregations/bucket/BestBucketsDeferringCollector"
MULTI_BUCKET = "org/opensearch/search/aggregations/MultiBucketCollector"
MECHANISM = (
    PROCESSOR + "#processPostCollection(Lorg/apache/lucene/search/Collector;)V",
    MULTI_BUCKET + "#postCollection()V",
    DEFERRER + "#postCollection()V",
    DEFERRER + "#finishLeaf()V",
)


def snapshot():
    raw = command(["docker", "exec", "rca-os", "java", "-cp", "/measure/method-agent.jar", "rca.MethodEntryAgent"],
                  timeout=30)
    lines = raw.splitlines()
    if not lines or not lines[0].startswith("methods\t") or lines[-1] != "end":
        raise ValueError(f"Incomplete snapshot: {raw!r}")
    n = int(lines[0].split("\t")[-1])
    methods = {}
    for line in lines[1:-1]:
        value, method = line.split("\t", 1)
        if value == "error" or method in methods:
            raise ValueError(f"Untrustworthy instrumentation: {line}")
        methods[method] = int(value)
    if n < 100:
        raise ValueError(f"Expected instrumentation across the entire aggregation package: {n}")
    return n, methods


def interactions(samples):
    observed = set().union(*(row.keys() for row in samples))
    absolute, ratios = {}, {}
    for method in observed:
        breadth, failing, depth, depth_min = [row.get(method, 0) for row in samples]
        absolute[method] = abs(failing - breadth - depth_min + depth)
        ratio = Fraction((failing + 1) * (depth + 1), (breadth + 1) * (depth_min + 1))
        ratios[method] = max(ratio, 1 / ratio) - 1
    return {
        "observed_methods": len(observed),
        "absolute": absolute,
        "ratios": ratios,
    }


def summarize(samples):
    all_scores = interactions(samples)
    rows = {}
    for name in ("absolute", "ratios"):
        scores = all_scores[name]
        # Include the entire tied group containing the tenth position.
        tenth = sorted(scores.values(), reverse=True)[9]
        top = sorted(key for key, value in scores.items() if value > 0 and value >= tenth)
        rows[name] = {
            "hypothesis_ranks": rank(scores, MECHANISM),
            "top": [{"method": key, "score": str(scores[key]), "rank": rank(scores, (key,))[key]}
                    for key in sorted(top, key=lambda x: (-scores[x], x))],
            "positive_methods": sum(value > 0 for value in scores.values()),
        }
    return {
        "observed_methods": all_scores["observed_methods"],
        "rankings": rows,
        "mechanism_counts": {method: [row.get(method, 0) for row in samples] for method in MECHANISM},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("variant", choices=("suspect", "fixed"))
    args = parser.parse_args()
    work = args.work.resolve()
    base = Path(__file__).resolve().parents[1] / "aggregation-count"
    probe = load_probe(base / "probe.py")
    probe.main()
    details = json.loads(Path("result.json").read_text())
    assert details["version"] == "2.14.0"
    tests = details["tests"]
    expected_good = [True, args.variant == "fixed", True, True]
    assert [row["correct"] for row in tests] == expected_good, details
    if args.variant == "suspect":
        assert tests[1]["observed"] == {"get": [86, 172], "delete": [52, 104]}, details

    raw, rounds = [], []
    for order in ROUNDS:
        windows = {}
        for index in (*order, "idle"):
            for _ in range(2):
                for test in tests:
                    read_result(probe, test["query"], test["observed"], "warmup")
            snapshot()
            if index == "idle":
                time.sleep(.025)
            else:
                row = tests[index]
                read_result(probe, row["query"], row["observed"], index)
            windows[index] = snapshot()
        idle = windows["idle"][1]
        samples = [windows[index][1] for index in range(len(tests))]
        rounds.append({
            "order": order,
            "registered_methods": [windows[index][0] for index in range(len(tests))],
            "idle": idle,
            **summarize(samples),
        })
        raw.append({"order": order, "queries": samples, "idle": idle})
    result = {
        "variant": args.variant, "fixture": details, "rounds": rounds,
        "server_jar_sha256": digest(work / "server.jar"),
        "agent_sha256": digest(work / "method-agent.jar"),
    }
    (work / "method-results.json").write_text(json.dumps({**result, "raw": raw}, indent=2) + "\n")
    print("METHOD_RESULT " + json.dumps(result), flush=True)


if __name__ == "__main__":
    main()
