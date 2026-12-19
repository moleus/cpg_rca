"""One row per verified pair, with optional localization scores. No raw text."""

import csv
import json
from pathlib import Path

from build import write


def read(group, name):
    with (group / name).open() as stream:
        return list(csv.DictReader(stream))


def rows():
    ids = set()
    for cohort, group in [("initial", Path(".")), ("replication", Path("validation"))]:
        issues = {r["issue"]: r for r in read(group, "issues.csv")}
        files = {}
        for r in read(group, "targets.csv"):
            files.setdefault(r["issue"], []).append(r["path"])
        ranking = {r["issue"]: r for r in read(group, "results.csv")}
        tail = {r["issue"]: r for r in read(group, "protected.csv")}
        for link in read(group, "links.csv"):
            if link["strict"] != "1":
                continue
            k = link["issue"]
            assert k not in ids
            ids.add(k)
            info = issues[k]
            assert len(files[k]) == int(link["java_m"])
            assert (k in ranking) == (int(info["log_lines"]) > 0)
            yield dict(
                issue=k,
                cohort=cohort,
                repository=link["repo"],
                created=info["created"],
                resolved=info["resolved"],
                log_lines=info["log_lines"],
                frames=info["frames"],
                report_url="https://issues.apache.org/jira/browse/" + k,
                fix_url="https://github.com/apache/"
                + link["repo"]
                + "/commit/"
                + link["fix"],
                fix=link["fix"],
                parent=link["parent"],
                java_files=link["java_m"],
                paths_truncated=int(len(files[k]) > 120),
                paths=json.dumps(files[k][:120], separators=(",", ":")),
                fields_sha256=info["fields_sha256"],
                **{
                    name: ranking.get(k, {}).get(name, "")
                    for name in ["candidates", "bm25", "both"]
                },
                **{
                    name: tail.get(k, {}).get(name, "")
                    for name in ["pairs", "named_same", "named_freq", "named_pairs"]
                },
            )


if __name__ == "__main__":
    data = list(rows())
    write("cases.csv", data)
    print(len(data), sum(int(r["log_lines"]) > 0 for r in data))
