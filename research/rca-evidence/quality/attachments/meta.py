"""Public attachment metadata by key. Keep all private filenames, contents and identities out of exports."""

from pathlib import Path
import csv, json, os, subprocess, time, urllib.parse
from collections import Counter
import hashlib

HERE = Path(__file__).resolve().parent
LAB = HERE.parents[1]
CACHE = Path(os.environ.get("RCA_QUALITY", "/tmp/quality")) / "attach"
CACHE.mkdir(parents=True, exist_ok=True)


def read(path):
    with open(path) as f:
        return list(csv.DictReader(f))


def save(name, rows):
    with (HERE / name).open("w") as f:
        out = csv.DictWriter(f, rows[0].keys(), lineterminator="\n")
        out.writeheader()
        out.writerows(rows)


def sample():
    return {
        r["key"]: r
        for x in [LAB / "deep", LAB / "deep/fresh"]
        for r in read(x / "sample.csv")
    }


def collect():
    keys = sorted(sample())
    for i in range(0, len(keys), 80):
        part = keys[i : i + 80]
        f = CACHE / (hashlib.sha256(",".join(part).encode()).hexdigest() + ".json")
        if not f.exists():
            query = urllib.parse.urlencode(
                dict(
                    jql="key in (" + ",".join(part) + ")",
                    maxResults=100,
                    fields="attachment,created,resolutiondate",
                )
            )
            data = json.loads(
                subprocess.check_output(
                    [
                        "curl",
                        "-fsSL",
                        "--retry",
                        "3",
                        "--max-time",
                        "40",
                        "https://issues.apache.org/jira/rest/api/2/search?" + query,
                    ]
                )
            )
            assert sorted(r["key"] for r in data["issues"]) == part
            keep = {
                r["key"]: dict(
                    created=r["fields"]["created"],
                    files=[
                        {
                            field: a.get(field)
                            for field in (
                                "id",
                                "size",
                                "created",
                                "filename",
                                "mimeType",
                                "content",
                            )
                        }
                        for a in r["fields"].get("attachment", [])
                    ],
                )
                for r in data["issues"]
            }
            f.write_text(json.dumps(keep))
            time.sleep(0.45)
        yield from json.loads(f.read_text()).items()


if __name__ == "__main__":
    files = dict(collect())
    print(len(files), sum(bool(v["files"]) for v in files.values()))
    print(
        Counter(
            Path(f["filename"]).suffix.lower()
            for v in files.values()
            for f in v["files"]
        ).most_common(18)
    )
