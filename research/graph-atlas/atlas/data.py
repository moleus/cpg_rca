import csv, json, sys, subprocess
from pathlib import Path

root = Path(sys.argv[1]).resolve()
source = root / "research/rca-evidence/apache"
sys.path.insert(0, str(source))


def rows(path):
    with open(path, encoding="utf-8-sig") as f:
        yield from csv.DictReader(f)


def cohort(repo):
    return [
        r
        for r in rows(source / "cases.csv")
        if r["repository"] == repo and int(r["log_lines"])
    ]


def fetch():
    cases = [
        r
        for r in rows(source / "cases.csv")
        if r["repository"] in ("kafka", "zookeeper", "flink") and int(r["log_lines"])
    ]
    for i in range(0, len(cases), 40):
        path = root / f"jira-all-{i}.json"
        if path.exists():
            continue
        keys = ",".join(r["issue"] for r in cases[i : i + 40])
        data = subprocess.check_output(
            [
                "curl",
                "-fsSG",
                "--retry",
                "2",
                "--max-time",
                "60",
                "--data-urlencode",
                f"jql=key in ({keys})",
                "--data",
                "maxResults=50&fields=summary,description,created,resolutiondate",
                "https://issues.apache.org/jira/rest/api/2/search",
            ]
        )
        assert len(json.loads(data)["issues"]) == len(cases[i : i + 40])
        path.write_bytes(data)


def queries():
    return {
        x["key"]: x["fields"]
        for p in root.glob("jira-all-*.json")
        for x in json.loads(p.read_bytes())["issues"]
    }


if __name__ == "__main__":
    fetch()
