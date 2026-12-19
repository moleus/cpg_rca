"""Fetch only public issue priority and timestamps. No free text, no author data."""

from common_a import CACHE, registry, write
from datetime import datetime
import hashlib, json, subprocess, time


def get(keys):
    name = hashlib.sha256(",".join(keys).encode()).hexdigest()[:20]
    path = CACHE / ("priority-" + name + ".json")
    if not path.exists():
        body = subprocess.check_output(
            [
                "curl",
                "-fsSL",
                "--retry",
                "3",
                "--max-time",
                "55",
                "-G",
                "https://issues.apache.org/jira/rest/api/2/search",
                "--data-urlencode",
                "jql=key in (" + ",".join(keys) + ")",
                "--data-urlencode",
                "maxResults=100",
                "--data-urlencode",
                "fields=priority,created,resolutiondate",
            ]
        )
        d = json.loads(body)
        assert d["total"] == len(d["issues"])
        path.write_bytes(body)
        time.sleep(0.35)
    return json.loads(path.read_bytes())["issues"]


def run():
    data = registry()
    keys = sorted(data, key=lambda k: (data[k]["section"] != "scored", k))
    report = {}
    for i in range(0, len(keys), 80):
        for rec in get(keys[i : i + 80]):
            k = rec["key"]
            f = rec["fields"]
            begin = f["created"]
            end = f["resolutiondate"]
            seconds = (
                int(
                    (
                        datetime.fromisoformat(end) - datetime.fromisoformat(begin)
                    ).total_seconds()
                )
                if end
                else ""
            )
            report[k] = dict(
                issue=k,
                priority=(f["priority"] or {}).get("name", ""),
                created=begin,
                resolution=end,
                seconds=seconds,
            )
        if i % 800 == 0:
            print(i, len(report), flush=True)
    assert set(report) == set(data), set(data) - set(report)
    write("priority.csv", [report[k] for k in sorted(report)])


if __name__ == "__main__":
    run()
