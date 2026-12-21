"""Reproduce the 23 cached Jira pagesets, including an empty project."""

import json
import subprocess
import time
from urllib.parse import urlencode

from .ninth import cache, descriptions, intake, wave


def fetch(prefix):
    out = cache / "jira" / prefix
    out.mkdir(parents=True, exist_ok=True)
    total = None
    offset = 0
    files = set()
    while total is None or offset < total:
        file = out / f"{offset:05d}.json"
        files.add(file)
        if not file.exists():
            query = urlencode(
                {
                    "jql": f"project = {prefix} AND issuetype = Bug AND resolution = Fixed ORDER BY key DESC",
                    "maxResults": 500,
                    "fields": "summary,description,created,resolutiondate",
                    "startAt": offset,
                }
            )
            blob = subprocess.check_output(
                [
                    "curl",
                    "-fsSL",
                    "--max-time",
                    "90",
                    "--retry",
                    "4",
                    "https://issues.apache.org/jira/rest/api/2/search?" + query,
                ]
            )
            time.sleep(0.6)
        else:
            blob = file.read_bytes()
        page = json.loads(blob)
        if total is None:
            total = page["total"]
        assert total == page["total"] and page["startAt"] == offset
        assert page["issues"] or total == offset == 0
        offset += len(page["issues"])
        assert offset <= total
        if not file.exists():
            tmp = file.with_suffix(".writing")
            tmp.write_bytes(blob)
            tmp.replace(file)
    assert files == set(out.glob("*.json"))
    print(prefix, total, flush=True)
    return total


if __name__ == "__main__":
    assert __debug__ and wave == "fourteenth" and len(intake) == 23
    assert sum(map(fetch, intake)) == 11572
    print("verified descriptions", len(descriptions()))
