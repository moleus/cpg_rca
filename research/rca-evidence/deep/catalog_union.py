"""One row per fixed Apache issue with a matched Java edit and ordinary log lines."""

from collections import Counter
import csv, subprocess, sys
from pathlib import Path
import io, re, hashlib, json
from urllib.request import urlopen

ATLAS = "288a174c38493927a317caa29e560ce86d256f19"
DIR = Path(__file__).resolve().parent
BASE = DIR.parent / "apache"


def read(path):
    with path.open() as f:
        return list(csv.DictReader(f))


def materialize():
    store = {}
    samples = {
        r["key"]: r["split"]
        for p in (DIR, DIR / "fresh")
        for r in read(p / "sample.csv")
    }

    def add(r, origin):
        k = r["issue"]
        repo = r["repo"]
        issue_url = "https://issues.apache.org/jira/browse/" + k
        fix_url = "https://github.com/apache/" + repo + "/commit/" + r["fix"]
        x = dict(
            issue=k,
            repo=repo,
            log_lines=r["logs"],
            files=r["files"],
            parent=r["parent"],
            fix=r["fix"],
            fields_sha256=r["fields_sha256"],
            sample=samples.get(k, ""),
            source=origin,
            issue_url=issue_url,
            fix_url=fix_url,
        )
        if k in store:
            old = store[k]
            assert all(
                old[field] == x[field]
                for field in (
                    "parent",
                    "fix",
                    "fields_sha256",
                    "repo",
                    "log_lines",
                    "files",
                )
            ), (old, x)
            old["source"] += "+" + origin
        else:
            store[k] = x

    for p, label in [
        (BASE, "apache"),
        (BASE / "validation", "validation"),
        (DIR / "fresh", "fresh"),
    ]:
        issues = {r["issue"]: r for r in read(p / "issues.csv") if int(r["log_lines"])}
        for r in read(p / "links.csv"):
            if r["strict"] == "1" and r["issue"] in issues:
                meta = issues[r["issue"]]
                add(
                    dict(
                        **r,
                        fields_sha256=meta["fields_sha256"],
                        logs=meta["log_lines"],
                        files=r["java_m"],
                    ),
                    label,
                )
    assert len(store) == 4185
    digests = {}
    for name in ["external-pairs", "reserve-pairs", "peer-overlap"]:
        path = "research/graph-atlas/results/" + name + ".csv"
        if "--web" in sys.argv:
            data = urlopen(
                "https://raw.githubusercontent.com/moleus/cpg_rca/"
                + ATLAS
                + "/"
                + path,
                timeout=60,
            ).read()
        else:
            data = subprocess.check_output(["git", "show", ATLAS + ":" + path])
        digests[name] = hashlib.sha256(data).hexdigest()
        rows = list(csv.DictReader(io.StringIO(data.decode())))
        if name == "peer-overlap":
            common = {
                r["issue"]
                for r in rows
                if all(
                    r[x] == "1"
                    for x in [
                        "same_key",
                        "same_parent",
                        "same_fix",
                        "same_fields",
                        "in_sample",
                    ]
                )
            }
            assert len(common) == 653
            assert common == {k for k in store if "+" in store[k]["source"]}
        else:
            for r in rows:
                assert r["strict"] == "1" and int(r["logs"]) > 0
                add(r, "atlas_" + name.split("-")[0])
    path = DIR / "catalog_sources.json"
    if path.exists():
        assert json.loads(path.read_text()) == digests
    path.write_text(json.dumps(digests, sort_keys=True, indent=2) + "\n")
    with (DIR / "catalog.csv").open("w") as f:
        out = csv.DictWriter(f, next(iter(store.values())).keys(), lineterminator="\n")
        out.writeheader()
        out.writerows(store[k] for k in sorted(store))


def verify():
    rows = read(DIR / "catalog.csv")
    assert len(rows) == len({r["issue"] for r in rows}) == 4791
    assert len({r["repo"] for r in rows}) == 20
    assert all(
        int(r["files"]) > 0
        and int(r["log_lines"]) > 0
        and all(re.fullmatch("[0-9a-f]{40}", r[k]) for k in ["fix", "parent"])
        for r in rows
    )
    print("repositories", Counter(r["repo"] for r in rows))
    print("source", Counter(r["source"] for r in rows))
    print("sample", Counter(r["sample"] for r in rows))
    print(
        "issues",
        len(rows),
        "distinct fixes",
        len({r["fix"] for r in rows}),
        "distinct parents",
        len({r["parent"] for r in rows}),
    )


if __name__ == "__main__":
    if "--build" in sys.argv:
        materialize()
    verify()
