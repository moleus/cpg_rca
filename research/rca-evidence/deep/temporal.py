"""Retrospective vs first-parent code available before report creation.
No ground truth used to choose the older version, conditional on known branch.
"""

import datetime
import json
import subprocess
import sys

from trees import read_tree
from trees import tree as cache_tree

from inputs import TMP, cases, read, root, tree, write


def generate():
    data = []
    for repo in ("hive", "hadoop", "cassandra", "hbase"):
        home = root(repo)
        git = ["git", "-C", str(home / repo)]
        cache = TMP / "ancestors"
        cache.mkdir(exist_ok=True)
        for i, c in enumerate(cases(repo)):
            file = cache / c["key"]
            if not file.exists():
                t = (
                    int(
                        datetime.datetime.fromisoformat(
                            json.loads(
                                (TMP / "edits" / (c["key"] + ".json")).read_text()
                            )["fields"]["created"]
                        ).timestamp()
                    )
                    - 1
                )
                commit = subprocess.check_output(
                    [
                        *git,
                        "rev-list",
                        "--timestamp",
                        "--first-parent",
                        "--max-count=1",
                        "--before=@" + str(t),
                        c["parent"],
                    ],
                    text=True,
                ).split()
                if not commit:
                    data.append(
                        dict(
                            issue=c["key"],
                            repo=repo,
                            split=c["split"],
                            earlier="",
                            same=0,
                            hours_prior=-1,
                            now=len(tree(c)),
                            then=0,
                            new_or_changed=-1,
                            removed=-1,
                        )
                    )
                    continue
                stamp, sha = commit
                assert int(stamp) <= t
                cache_tree((home, repo, sha))
                now = tree(c)
                prior = read_tree(home, sha)
                diff = sum(prior.get(p) != b for p, b in now.items())
                meta = dict(
                    issue=c["key"],
                    repo=repo,
                    split=c["split"],
                    earlier=sha,
                    same=int(sha == c["parent"]),
                    hours_prior=(t - int(stamp)) // 3600,
                    now=len(now),
                    then=len(prior),
                    new_or_changed=diff,
                    removed=len(prior.keys() - now.keys()),
                )
                file.write_text(json.dumps(meta))
            data.append(json.loads(file.read_text()))
            if i % 100 == 0:
                print(repo, i, flush=True)
    write("earlier.csv", data)
    print(len(data), sum(r["same"] for r in data))


def prepare(repo):
    out = TMP / "earlier" / repo
    out.mkdir(parents=True, exist_ok=True)
    blobs = set()
    with (out / "snapshots.tsv").open("w") as stream:
        for x in read("earlier.csv"):
            if x["repo"] != repo or not x["earlier"]:
                continue
            files = read_tree(root(repo), x["earlier"])
            blobs.update(files.values())
            print("@" + x["issue"], file=stream)
            for path, b in files.items():
                print(b, path, sep="\t", file=stream)
    with (out / "sources.raw").open("wb") as stream:
        subprocess.run(
            ["git", "-C", str(root(repo) / repo), "cat-file", "--batch"],
            input=("\n".join(sorted(blobs)) + "\n").encode(),
            stdout=stream,
            check=True,
        )
    print(repo, len(blobs), flush=True)
    subprocess.run(
        [str(TMP / "lex"), str(out), str(TMP / "views.tsv"), str(out / "ranks.tsv")],
        check=True,
    )


if __name__ == "__main__":
    if len(sys.argv) == 1:
        generate()
    else:
        for r in sys.argv[1:]:
            prepare(r)
