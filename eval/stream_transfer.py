"""Run pre-fixed RE3 alert thresholds, unchanged, on RE2 log streams."""

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import statistics
import sys

import pyarrow.parquet as pq
import tiktoken

from eval.log_alert import snapshot, alert, classify, RECENT
from eval.trace_evidence import BASE, fetch


def tokens(path, packet, encoding):
    end = packet["timestamp"]
    table = pq.read_table(
        path,
        columns=["container_name", "message"],
        filters=[("timestamp", ">=", end - RECENT), ("timestamp", "<", end)],
    )
    text = "\n".join(
        f"[{s}] {m or ''}"
        for s, m in zip(
            table["container_name"].to_pylist(), table["message"].to_pylist()
        )
    )
    summary = json.dumps(
        packet, separators=(",", ":"), sort_keys=True, ensure_ascii=False
    )
    return {
        "rows": table.num_rows,
        "raw_tokens_last_60s": len(encoding.encode_ordinary(text)),
        "packet_tokens": len(encoding.encode_ordinary(summary)),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--dataset", required=True, choices=["RE2-OB", "RE2-SS", "RE2-TT"]
    )
    parser.add_argument("--revision", required=True)
    parser.add_argument("--calibration", type=Path, required=True)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    a = parser.parse_args()
    if len(a.revision) != 40 or any(c not in "0123456789abcdef" for c in a.revision):
        parser.error("Use a full HF dataset SHA")
    root = a.cache / a.revision
    base = f"{BASE}/resolve/{a.revision}"
    cuts = json.loads(a.calibration.read_text())["thresholds"][a.dataset.split("-")[1]]
    encoding = tiktoken.get_encoding("o200k_base")
    index = pq.read_table(
        fetch(f"{base}/cases.parquet", root / "cases.parquet")
    ).to_pylist()
    cases = [c for c in index if c["dataset"] == a.dataset]
    observed = [c for c in cases if c["has_logs"]]
    if len(cases) != 90 or not observed:
        raise ValueError(f"Unexpected RE2 case count: {len(cases)}")

    def download(c):
        rel = c["case"] + "/logs.parquet"
        return fetch(f"{base}/{rel}", root / rel)

    reports = []
    with ThreadPoolExecutor(4) as pool:
        for c, p in zip(observed, pool.map(download, observed)):
            points = snapshot(p)
            methods = {}
            for name in ("mix", "volume", "either"):
                methods[name] = classify(
                    alert(points, cuts, name, True),
                    c["inject_time"],
                    c["root_cause_service"],
                )
            # Count equivalent transport formats only. No raw message is exported.
            if "packet" in methods["mix"]:
                methods["mix"]["cost"] = tokens(p, methods["mix"]["packet"], encoding)
            reports.append(
                {
                    "case": c["case"],
                    "label": c["root_cause_service"],
                    "fault": c["fault"],
                    "sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
                    "results": methods,
                    "stream_windows": len(points),
                }
            )
            print(c["case"], file=sys.stderr, flush=True)
    summary = {}
    for m in ("mix", "volume", "either"):
        outcomes = [r["results"][m] for r in reports]
        timely = [o for o in outcomes if o["outcome"] == "in_window"]
        summary[m] = {
            **Counter(o["outcome"] for o in outcomes),
            "missing_input": len(cases) - len(reports),
            "timely_top1": sum(o["rank"] == 1 for o in timely),
            "timely_top3": sum(0 < (o["rank"] or 0) <= 3 for o in timely),
            "median_delay": statistics.median(o["delay"] for o in timely)
            if timely
            else None,
        }
    cost = [
        r["results"]["mix"]["cost"] for r in reports if "cost" in r["results"]["mix"]
    ]
    summary["tokens"] = (
        {
            k: statistics.median(c[k] for c in cost)
            for k in ("raw_tokens_last_60s", "packet_tokens", "rows")
        }
        if cost
        else {}
    )
    summary["packets_counted"] = len(cost)
    a.output.write_text(
        json.dumps(
            {
                "dataset": a.dataset,
                "revision": a.revision,
                "thresholds": cuts,
                "summary": summary,
                "cases": reports,
            },
            sort_keys=True,
            indent=2,
        )
    )
    print("STREAM_SUMMARY", json.dumps(summary, sort_keys=True))


if __name__ == "__main__":
    main()
