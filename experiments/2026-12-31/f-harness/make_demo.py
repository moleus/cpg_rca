"""Generate deterministic, purely synthetic Java histories in separate bare Git stores."""
import argparse
import os
import shutil
import subprocess
from pathlib import Path

from common import git, write_rows

# Findings are planted controls. Independent of rank.py and evaluate.py.
CASES = {
    "primer": [
        ("open", "Decode header mismatch", "archive member", [[("decodeHeader", "cause")]]),
    ],
    "alpha": [
        ("echo", "Amber retry quasar", "queue stops draining", [[("amberSettle", "cause")]]),
        ("clay", "Indigo metric corrupt", "count unexpectedly increases", [[("indigoMetric", "cause")]]),
        ("moss", "Quartz export blank", "missing rows", None),
        ("reef", "Cedar index stale", "lookup returns old entries", [[("cedarIndex", "touched")]]),
    ],
    "beta": [
        ("fern", "Violet burst ledger", "balance lost", [[("violetBurstSeal", "cause"),
                                                          ("violetBurstLedger", "touched")]]),
        ("pond", "Bronze timestamp drift", "bad timezone adjustment", [[("bronzeTimestamp", "cause")]]),
        ("oak", "Birch audit fails", "new events silently dropped", [[("birchAudit", "added")]]),
    ],
    "gamma": [
        ("wind", "Satin output torn", "partial response", [[("mechanism", "cause")]]),
        ("lake", "Coral checksum", "records discarded after merge",
         [[("hiddenGuard", "cause")], [("coralChecksum", "cause")]]),
        ("dune", "Marble icon absent", "panel rendering error", [[("marbleIcon", "cause")]]),
    ],
}


def methods(repo):
    if repo == "primer":
        return {"decodeHeader": "return 0;"}
    if repo == "alpha":
        return {
            "amberRetryQuasar": "return amberSettle();",
            "amberSettle": "return 0;",
            **{f"amberRetryProbe{i}": "return 0;" for i in range(11)},
            "indigoMetric": "return 0;", "quartzExport": "return 0;", "cedarIndex": "return 0;"
        }
    if repo == "beta":
        return {
            "violetBurstLedger": "return violetMonitor();", "violetMonitor": "return 0;",
            **{f"violetBurstLog{i}": "return 0;" for i in range(8)},
            "violetBurstSeal": "int a = 0; int b = 0; return a + b;",
            "bronzeTimestamp": "return 0;"
        }
    return {
        **{f"satinTrace{i}": "return 0;" for i in range(22)},
        "mechanism": "return 0;", "coralChecksum": "return 0;",
        "hiddenGuard": "return 0;", "marbleIcon": "return 0;"
    }


def commit(store, repo, entries, when, previous=None):
    text = "package " + repo + ";\nclass Sensor {\n"
    text += "".join(f"    int {name}() {{ {body} }}\n" for name, body in entries.items())
    text += "}\n"
    oid = git(store, "hash-object", "-w", "--stdin", data=text.encode()).strip()
    tree = git(store, "mktree", data=b"100644 blob " + oid + b"\tSensor.java\n").decode().strip()
    args = ["git", "-C", str(store), "-c", "commit.gpgsign=false", "commit-tree", tree]
    if previous:
        args += ["-p", previous]
    env = dict(os.environ)
    for role in ("AUTHOR", "COMMITTER"):
        env["GIT_" + role + "_NAME"] = "Synthetic Fixture"
        env["GIT_" + role + "_EMAIL"] = "fixture@example.invalid"
        env["GIT_" + role + "_DATE"] = when
    sha = subprocess.check_output(args, input=b"Fixture\n", env=env).decode().strip()
    git(store, "update-ref", "refs/heads/main", sha)
    return sha


def method_id(repo, name):
    return f"Sensor.java::{repo}.Sensor#{name}()"


def build(root):
    root.mkdir(exist_ok=False, parents=True)
    public = root / "blind"
    private = root / "evaluation"
    queries, labels = [], []
    for repo, cases in CASES.items():
        store, full = public/"source"/repo, private/"history"/repo
        store.parent.mkdir(exist_ok=True, parents=True)
        subprocess.run(["git", "init", "--bare", "--quiet", "--object-format=sha1",
                        "--template=", "-b", "main", str(store)], check=True)
        dev = repo == "primer"
        year = "2023" if dev else "2024"
        entries = methods(repo)
        source = commit(store, repo, entries, year + "-01-01T10:00:00Z")
        shutil.copytree(store, full)
        previous = source
        day = 1
        for case, title, body, edits in cases:
            queries.append(dict(v=1, kind="query", case_id=case, repo=repo, family=repo,
                                cluster=case, aliases=[repo + "-" + case], split="dev" if dev else "test",
                                title=title, body=body, source_sha=source,
                                source_available_at=year + "-01-02T00:00:00Z",
                                reported_at=year + "-02-01T08:00:00Z", query_at=year + "-02-01T09:00:00Z",
                                report_ref="synthetic-report/" + case, source_ref="synthetic-git/" + repo))
            if edits is None:
                continue
            fixes = []
            for group in edits:
                changes = []
                for name, role in group:
                    old = None if role == "added" else method_id(repo, name)
                    new = "bronzeInstant" if name == "bronzeTimestamp" else name
                    if new != name:
                        del entries[name]
                    entries[new] = "return 1;" if role != "touched" else "/* audit */ " + entries[name]
                    changes.append(dict(role="cause" if role == "added" else role,
                                        before=old, after=method_id(repo, new)))
                day += 1
                previous = commit(full, repo, entries, f"{year}-03-{day:02d}T12:00:00Z", previous)
                fixes.append(dict(sha=previous, changes=changes))
            labels.append(dict(v=1, kind="labels", case_id=case, adjudicated_at=year+"-04-01T00:00:00Z",
                               evidence="synthetic-oracle/" + case, fixes=fixes))
    write_rows(public / "manifest.jsonl", queries)
    write_rows(private / "labels.jsonl", labels)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("new_directory", type=Path)
    build(parser.parse_args().new_directory)
