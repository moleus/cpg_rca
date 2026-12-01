"""Evaluate the production CLI on paired windows and the upstream RetryService oracle."""
import argparse
from collections import Counter
import csv
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
HF = "https://huggingface.co/datasets/phamquiluan/RCAEval/resolve/8b6c06a7a15bcecdbf70b611a13b789c5925dc17"


def get(path, key):
    dest = path / key
    if not dest.exists():
        dest.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["curl", "-fsSL", "--retry", "4", "--retry-all-errors",
                        f"{HF}/{key}", "-o", str(dest) + ".part"], check=True)
        Path(str(dest) + ".part").replace(dest)
    return dest


def predict(events, alert, artifacts, output, cpg=None):
    subprocess.run([sys.executable, str(ROOT / "runtime_analyzer.py"), "--logs", str(events),
                    "--inject-time", str(alert), "--rank-window-sec", "300", "--rank-limit", "999",
                    "--artifacts-dir", str(artifacts), "--output", str(output), *(["--cpg-root", str(cpg)] if cpg else [])], check=True)
    return json.loads(output.read_text())


def strict_rank(candidates, label):
    score = next((c["score"] for c in candidates if c["service"] == label), None)
    if score is not None:
        return sum(c["score"] >= score for c in candidates)


def benchmark(data, graphs, out, cpg=None):
    import pyarrow.parquet as pq

    if (data / "cases.csv").exists():
        with (data / "cases.csv").open(newline="") as stream:
            catalog = list(csv.DictReader(stream))
    else:
        catalog = pq.read_table(get(data, "cases.parquet")).to_pylist()
    cases = [c for c in catalog if c["dataset"] == "RE3-OB"]
    if len(cases) != 30 or len({c["case"] for c in cases}) != 30:
        raise ValueError("Unexpected RE3-OB catalog")
    evidence = []
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        empty = tmp / "empty"
        empty.mkdir()
        for case in cases:
            alert = int(case["inject_time"])
            src = get(data, f'{case["case"]}/logs.parquet')
            events = pq.read_table(src, columns=["timestamp", "container_name", "message"],
                                   filters=[("timestamp", ">=", alert - 300),
                                            ("timestamp", "<", alert + 300)])
            # Neutral path and columns. Case and label are available only in the evaluator.
            with (tmp / "events.csv").open("w", newline="") as stream:
                writer = csv.writer(stream)
                writer.writerow(["timestamp", "service", "message"])
                writer.writerows(zip(*(events[name].to_pylist() for name in events.column_names)))
            row = {"case": case["case"], "events": len(events),
                   "logs_sha256": sha256(src.read_bytes()).hexdigest()}
            for method, artifacts in [("logs", empty), ("generated", graphs)]:
                report = predict(tmp / "events.csv", alert, artifacts, tmp / "rank.json", cpg if method == "generated" else None)
                candidates = report["candidates"]
                row[method] = {"strict_rank": strict_rank(candidates, case["root_cause_service"]),
                               "candidates": candidates, "windows": report["windows"]}
            evidence.append(row)
    summary = {}
    for k in [1, 3]:
        pairs = Counter(tuple(bool(row[m]["strict_rank"] and row[m]["strict_rank"] <= k)
                              for m in ["logs", "generated"]) for row in evidence)
        summary[f"top{k}"] = {"logs": sum(n for (a, b), n in pairs.items() if a),
                             "generated": sum(n for (a, b), n in pairs.items() if b),
                             "gained": pairs[False, True], "lost": pairs[True, False], "n": len(evidence)}
    summary["any_generated_rpc_witness"] = sum(any(c["rpc_witnesses"] for c in row["generated"]["candidates"])
                                               for row in evidence)
    out.write_text(json.dumps({"summary": summary, "cases": evidence}, ensure_ascii=False))
    print("E2E_PAIRED", json.dumps(summary), flush=True)
    for row in evidence:
        top = row["generated"]["candidates"][:3]
        witness = next((w for c in top for w in c["rpc_witnesses"]), None)
        short = {"case": row["case"], "events": row["events"], "logs_sha256": row["logs_sha256"],
                 "ranks": [row[m]["strict_rank"] for m in ("logs", "generated")],
                 "top": [c["service"] for c in top], "witness": witness}
        print("E2E_CASE", json.dumps(short, separators=(",", ":")), flush=True)


def retry(dot, out):
    sys.path.insert(0, str(ROOT))
    from eval.comparison.run import build_cpg_rca, canon, load_fixture

    comparison = ROOT / "eval/comparison"
    executions, traces, _, invalid, _ = load_fixture(comparison / "data/fixture_data")
    events = {key: [canon(e["message"]) for e in seq] for key, seq in traces.items()}
    split = {key: row["split"] for key, row in executions.items()}
    for row in invalid:
        key = row["case_id"]
        events[key] = [canon(e) for e in row["events"]]
        split[key] = "invalid"
    with (comparison / "reports/full/per_execution.csv").open() as stream:
        baseline = {r["case_id"]: r["decision"] == "accepted" for r in csv.DictReader(stream)
                    if r["method"] == "cpg_rca"}
    with tempfile.TemporaryDirectory() as tmp:
        model, _, _, _ = build_cpg_rca(dot, Path(tmp))
        accepted = {key: model.check(seq)[0] for key, seq in events.items()}
    assert set(accepted) == set(baseline)
    result = {"agreed": sum(v == baseline[k] for k, v in accepted.items()), "n": len(baseline),
              "splits": {s: [sum(accepted[k] for k in split if split[k] == s), sum(v == s for v in split.values())]
                         for s in sorted(set(split.values()))}}
    out.write_text(json.dumps({"summary": result, "accepted": accepted}))
    print("E2E_RETRY", json.dumps(result), flush=True)
    if result["agreed"] != result["n"]:
        raise ValueError("RetryService decisions differ from upstream")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    p = modes.add_parser("benchmark")
    for field in ("data", "graphs", "out"):
        p.add_argument(field, type=Path)
    p.add_argument("--cpg", type=Path)
    p = modes.add_parser("retry")
    p.add_argument("dot", type=Path)
    p.add_argument("out", type=Path)
    args = parser.parse_args()
    if args.mode == "benchmark":
        benchmark(args.data, args.graphs, args.out, args.cpg)
    else:
        retry(args.dot, args.out)
