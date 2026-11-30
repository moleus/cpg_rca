"""Summarize nine downloaded original-baro-*/results.json files."""
import argparse
from collections import Counter
import json
from pathlib import Path


def summarize(rows, detector, scorer):
    arms = [r["arms"][detector] for r in rows]
    ranks = [arm["conservative_service_rank"].get(scorer)
             if arm["status"] == "timely" else None for arm in arms]
    return {"statuses":dict(Counter(a["status"] for a in arms)),
            "top1_all":sum(r == 1 for r in ranks),
            "top3_all":sum(r is not None and r <= 3 for r in ranks),
            "n":len(rows)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("artifacts", type=Path)
    args = parser.parse_args()
    reports = [json.loads(p.read_text()) for p in sorted(args.artifacts.rglob("results.json"))]
    expected = {f"RE{i}-{system}" for i in [1,2,3] for system in ["OB","SS","TT"]}
    if len(reports) != 9 or {r["dataset"] for r in reports} != expected:
        raise ValueError("Nine distinct strata required")
    rows = [c for r in reports for c in r["cases"]]
    if any(len(r["cases"]) != 2 for r in reports) or len({c["case"] for c in rows}) != 18:
        raise ValueError("Expected 18 distinct cases")
    for detector in ["original_bocpd","fraction_10pct"]:
        for scorer in ["BARO","KS"]:
            print(detector, scorer, json.dumps(summarize(rows, detector, scorer)))
    print("Actual posterior computations:", sum("posterior_sha256" in c for r in rows for c in r["calls"]))


if __name__ == "__main__":
    main()
