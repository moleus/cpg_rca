"""Create an evidence-linked service ranking from a CSV of runtime logs."""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

from src.online.service_ranking import METHODS, StaticCatalog, rank_services, summarize_logs


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--logs", type=Path, required=True)
    parser.add_argument("--boundary", type=float, required=True, help="Timestamp of the comparison boundary")
    parser.add_argument("--window-seconds", type=int, default=120)
    parser.add_argument("--artifacts-dir", type=Path)
    parser.add_argument("--candidate-service", action="append", default=[],
                        help="Include a known service even when it has no log rows; repeat as needed")
    parser.add_argument("--method", choices=METHODS, default="text_change")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    with args.logs.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    services = {row["container_name"] for row in rows} | set(args.candidate_service)
    catalog = StaticCatalog(args.artifacts_dir, services)
    summary = summarize_logs(rows, boundary=args.boundary, window_seconds=args.window_seconds,
                             candidate_services=services, catalog=catalog)
    text_rank, code_rank = rank_services(summary, "text_change"), rank_services(summary, "code_change")
    top = lambda result: [x["service"] for x in result["ranking"][:3]] if result["status"] != "no_signal" else []
    report = {"summary": summary, "result": rank_services(summary, args.method),
              "grouping_comparison": {
                  "text_top3": top(text_rank), "code_top3": top(code_rank),
                  "catalog_available": bool(catalog.hashes),
                  "top1_disagrees": top(text_rank)[:1] != top(code_rank)[:1],
                  "interpretation": "These are separate investigation orders. Agreement does not prove a cause; disagreement shows sensitivity to message grouping.",
              }}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({"output": str(args.output), "status": report["result"]["status"],
                      "top3": top(report["result"]),
                      "grouping_disagrees": report["grouping_comparison"]["top1_disagrees"]}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
