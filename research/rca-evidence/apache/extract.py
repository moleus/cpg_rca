"""Pack distinct parent Java blobs into a temporary stream for the ranker."""

import subprocess
import sys
from collections import defaultdict
from pathlib import Path

from trees import cohort, read_tree


def extract(root):
    jobs = defaultdict(set)
    with (root / "snapshots.tsv").open("w") as stream:
        for x in cohort():
            files = read_tree(root, x["parent"])
            jobs[x["repo"]].update(files.values())
            print("@" + x["issue"], file=stream)
            for path, sha in files.items():
                print(sha, path, sep="\t", file=stream)
    seen = set()
    with (root / "sources.raw").open("wb") as out:
        for repo, hashes in jobs.items():
            batch = sorted(hashes - seen)
            print(repo, len(batch), flush=True)
            subprocess.run(
                ["git", "-C", str(root / repo), "cat-file", "--batch"],
                input=("\n".join(batch) + "\n").encode(),
                stdout=out,
                check=True,
            )
            seen.update(batch)


if __name__ == "__main__":
    extract(Path(sys.argv[1]))
