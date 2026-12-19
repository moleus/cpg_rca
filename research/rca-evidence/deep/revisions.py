"""Reconstruct observable descriptions, fail closed for incomplete histories.
Cache only local description fields, dates and edit chains, never users.
"""

import json
import subprocess
import sys
import time
from collections import Counter
from datetime import datetime
from urllib.parse import urlencode

from inputs import BASE, TMP, build, cases, read, root, write

CACHE = TMP / "edits"
CACHE.mkdir(exist_ok=True)


def stamp(s):
    return datetime.fromisoformat(s).timestamp()


def fetch(keys):
    for i in range(0, len(keys), 35):
        batch = [k for k in keys[i : i + 35] if not (CACHE / (k + ".json")).exists()]
        if not batch:
            continue
        query = urlencode(
            dict(
                jql="key in (" + ",".join(batch) + ")",
                expand="changelog",
                fields="created,description,summary,resolutiondate",
                maxResults=50,
            )
        )
        answer = json.loads(
            subprocess.check_output(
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
        )
        for x in answer["issues"]:
            assert x["key"] in batch
            c = x.get("changelog", {})
            edits = []
            for h in c.get("histories", []):
                for it in h["items"]:
                    if it["field"].lower() == "description":
                        edits.append(
                            [
                                h["created"],
                                it.get("fromString") or "",
                                it.get("toString") or "",
                            ]
                        )
            info = dict(
                fields=x["fields"],
                edits=edits,
                full=c.get("startAt") == 0
                and c.get("total") == len(c.get("histories", [])),
            )
            (CACHE / (x["key"] + ".json")).write_text(json.dumps(info))
        print(i, len(batch), len(answer["issues"]), flush=True)
        time.sleep(1)


def rewind(item, threshold):
    text = item["fields"]["description"] or ""
    for when, before, after in reversed(
        sorted(item["edits"], key=lambda x: stamp(x[0]))
    ):
        if stamp(when) < threshold:
            break
        if after != text:
            return None
        text = before
    return text if item["full"] else None


def summarize():
    inputs = {r["issue"]: r for r in read(BASE / "cases.csv")}
    results = []
    clocks = {}
    for repo in sorted(set(x["repo"] for x in cases())):
        git = subprocess.check_output(
            ["git", "-C", str(root(repo) / repo), "log", "--format=%H %at %ct"],
            text=True,
        )
        for line in git.splitlines():
            sha, a, c = line.split()
            clocks[sha] = min(int(a), int(c))
    logs = {}
    for c in cases():
        k = c["key"]
        x = inputs[k]
        path = CACHE / (k + ".json")
        row = dict(
            issue=k,
            repo=c["repo"],
            split=c["split"],
            status="missing",
            edits=-1,
            late_edits=-1,
            original=-1,
            prepatch=-1,
            now=x["log_lines"],
            same_open=-1,
            same_patch=-1,
        )
        results.append(row)
        if not path.exists():
            continue
        item = json.loads(path.read_bytes())
        if build.digest(item["fields"]) != x["fields_sha256"]:
            row["status"] = "drift"
            continue
        cutoff = clocks[x["fix"]]
        created = stamp(item["fields"]["created"])
        if cutoff <= created:
            row["status"] = "author_before_open"
            continue
        row.update(
            edits=len(item["edits"]),
            late_edits=sum(stamp(t) >= cutoff for t, _, _ in item["edits"]),
        )
        pre = rewind(item, cutoff)
        op = rewind(item, 0)
        if pre is None or op is None:
            row["status"] = "incomplete"
            continue
        present = list(build.lines(item["fields"]["description"] or ""))
        opened = list(build.lines(op))
        prior = list(build.lines(pre))
        assert len(present) == int(row["now"])
        row.update(
            status="verified",
            original=len(opened),
            prepatch=len(prior),
            same_open=int(opened == present),
            same_patch=int(prior == present),
        )
        logs[k] = [opened, prior]
    (TMP / "rewound.json").write_text(json.dumps(logs))
    write("chronology.csv", results)
    for repo in sorted({r["repo"] for r in results}):
        rows = [r for r in results if r["repo"] == repo]
        print(
            repo,
            Counter(r["status"] for r in rows),
            {
                f: sum(r[f] == 0 for r in rows)
                for f in ("original", "prepatch", "same_open", "same_patch")
            },
        )


if __name__ == "__main__":
    if "--fetch" in sys.argv:
        fetch([c["key"] for c in cases()])
    summarize()
