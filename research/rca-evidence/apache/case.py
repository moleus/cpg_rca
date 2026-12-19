"""One strict issue -> public report, change, Java paths and optional log lines."""

import argparse
import csv
import json
import re
import subprocess
from pathlib import Path
from urllib.parse import quote

from build import digest, lines


def lookup(key, with_logs):
    for group in (Path("."), Path("validation")):

        def find(name):
            with (group / name).open() as stream:
                return [r for r in csv.DictReader(stream) if r["issue"] == key]

        links = [r for r in find("links.csv") if r["strict"] == "1"]
        if not links:
            continue
        (row,) = links
        (info,) = find("issues.csv")
        base = "https://github.com/apache/" + row["repo"]
        paths = [r["path"] for r in find("targets.csv")]
        result = {
            **info,
            **row,
            "report": "https://issues.apache.org/jira/browse/" + key,
            "change": base + "/commit/" + row["fix"],
            "sources": [
                base + "/blob/" + row["parent"] + "/" + quote(p, safe="/")
                for p in paths
            ],
        }
        if int(info["log_lines"]):
            result["ranks"] = find("results.csv")[0]
            result["followup"] = find("protected.csv")[0]
        if with_logs:
            url = (
                "https://issues.apache.org/jira/rest/api/2/issue/"
                + key
                + "?fields=summary,description,created,resolutiondate"
            )
            fields = json.loads(
                subprocess.check_output(["curl", "-fsSL", "--retry", "3", url])
            )["fields"]
            # Jira search truncates milliseconds. Single issue endpoint preserves them.
            for field in ("created", "resolutiondate"):
                if fields[field]:
                    fields[field] = re.sub(
                        r"\.\d{3}([+-]\d{4})$", r".000\1", fields[field]
                    )
            if digest(fields) != info["fields_sha256"]:
                raise ValueError("Jira fields changed after the snapshot")
            result["summary"] = fields["summary"]
            result["log_text"] = list(lines(fields["description"] or ""))
            assert len(result["log_text"]) == int(info["log_lines"])
        return result
    raise SystemExit("No strict match. See issues.csv and links.csv for coverage.")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("issue")
    p.add_argument(
        "--logs",
        action="store_true",
        help="fetch Jira fields from the public API and check snapshot hash",
    )
    args = p.parse_args()
    print(
        json.dumps(lookup(args.issue.upper(), args.logs), indent=2, ensure_ascii=False)
    )
