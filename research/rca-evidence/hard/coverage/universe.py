"""Count all tracked paths and Java filenames in each parent Git tree."""

import subprocess
import time

from common import WORK, cohort, root, write


def paths(group):
    repo = group[0]["repo"]
    git = ["git", "-C", str(root(group[0]) / repo)]
    memo = {}
    with subprocess.Popen(
        [*git, "cat-file", "--batch"], stdin=subprocess.PIPE, stdout=subprocess.PIPE
    ) as proc:

        def count(sha):
            if sha in memo:
                return memo[sha]
            proc.stdin.write(sha.encode() + b"\n")
            proc.stdin.flush()
            _, kind, n = proc.stdout.readline().split()
            assert kind == b"tree"
            blob = proc.stdout.read(int(n))
            assert proc.stdout.read(1) == b"\n"
            i = all_files = java = 0
            while i < len(blob):
                j = blob.index(b"\0", i)
                if blob.startswith(b"40000 ", i):
                    files, java_files = count(blob[j + 1 : j + 21].hex())
                    all_files += files
                    java += java_files
                else:
                    all_files += 1
                    java += blob[i:j].endswith(b".java")
                i = j + 21
            memo[sha] = (all_files, java)
            return memo[sha]

        for case in group:
            tracked, java = count(case["parent"] + "^{tree}")
            if case in (group[0], group[-1]):
                listing = subprocess.check_output(
                    [*git, "ls-tree", "-r", "--name-only", "-z", case["parent"]]
                )
                assert (tracked, java) == (
                    listing.count(b"\0"),
                    listing.count(b".java\0"),
                )
            yield {"issue": case["key"], "tracked": tracked, "java": java}
        proc.stdin.close()
        assert proc.wait() == 0


if __name__ == "__main__":
    WORK.mkdir(exist_ok=True, parents=True)

    for repo, rows in cohort().items():
        start = time.monotonic()
        write(WORK / (repo + "_universe.csv"), paths(rows))
        print(repo, round(time.monotonic() - start, 1), flush=True)
