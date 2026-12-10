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
    parser.add_argument("--method", choices=METHODS, default="text_change")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    with args.logs.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    catalog = StaticCatalog(args.artifacts_dir, {row["container_name"] for row in rows})
    summary = summarize_logs(rows, boundary=args.boundary, window_seconds=args.window_seconds, catalog=catalog)
    report = {"summary": summary, "result": rank_services(summary, args.method)}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({"output": str(args.output), "status": report["result"]["status"],
                      "top3": [x["service"] for x in report["result"]["ranking"][:3]]}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
