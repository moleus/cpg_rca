"""Cache public fixed bug descriptions locally. Never publish raw issue data."""

import argparse
import json
import subprocess
import time
from pathlib import Path
from urllib.parse import urlencode

PROJECTS = {
    "HIVE": "hive",
    "HDFS": "hadoop",
    "YARN": "hadoop",
    "MAPREDUCE": "hadoop",
    "HADOOP": "hadoop",
    "ZOOKEEPER": "zookeeper",
    "FLINK": "flink",
}


HOLDOUT = Path("holdout.json")
if HOLDOUT.exists():
    PROJECTS = {repo.upper(): repo for repo in json.loads(HOLDOUT.read_text())}


def fetch(root, project):
    out = root / "jira" / project
    out.mkdir(parents=True, exist_ok=True)
    offset = 0
    while True:
        file = out / f"{offset:05d}.json"
        if not file.exists():
            query = urlencode(
                dict(
                    jql=f"project = {project} AND issuetype = Bug AND resolution = Fixed ORDER BY key DESC",
                    maxResults=500,
                    fields="summary,description,created,resolutiondate",
                    startAt=offset,
                )
            )
            data = subprocess.check_output(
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
            page = json.loads(data)
            assert page["startAt"] == offset and page["issues"]
            file.write_bytes(data)
            time.sleep(0.6)
        page = json.loads(file.read_bytes())
        offset += len(page["issues"])
        print(project, offset, page["total"], page["issues"][0]["key"], flush=True)
        if offset >= page["total"]:
            break


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("projects", choices=list(PROJECTS), nargs="+")
    args = p.parse_args()
    for project in args.projects:
        fetch(args.root, project)
