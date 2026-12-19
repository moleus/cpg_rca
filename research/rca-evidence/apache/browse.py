"""Generate a self-contained offline viewer of scored issues. Only public metadata."""

import csv
import json
from pathlib import Path

with open("cases.csv") as f:
    data = [
        {
            k: v
            for k, v in row.items()
            if k not in ("fields_sha256", "fix", "report_url", "frames", "resolved")
        }
        for row in csv.DictReader(f)
        if row["bm25"]
    ]
template = Path("browse.html.in").read_text()
Path("browse.html").write_text(
    template.replace(
        "/*ROWS*/",
        json.dumps(data, ensure_ascii=True, separators=(",", ":")).replace(
            "<", r"\u003c"
        ),
    )
)
