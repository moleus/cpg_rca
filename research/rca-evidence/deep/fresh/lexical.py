"""One temporary source snapshot per project. Assembly never reads target paths."""

import subprocess, tempfile, sys
from pathlib import Path
if __package__:
    from .bootstrap import TMP, ROOT, repos, inputs
else:
    from bootstrap import TMP, ROOT, repos, inputs


def rank(repo, queries, out):
    with tempfile.TemporaryDirectory(dir=ROOT) as folder:
        td = Path(folder)
        sha = set()
        with (td / "snapshots.tsv").open("w") as stream:
            for c in inputs.cases(repo):
                files = inputs.tree(c)
                sha.update(files.values())
                print("@" + c["key"], file=stream)
                for p, b in files.items():
                    print(b, p, sep="\t", file=stream)
        print(repo, len(sha), flush=True)
        with (td / "sources.raw").open("wb") as stream:
            subprocess.run(
                ["git", "-C", str(ROOT / repo), "cat-file", "--batch"],
                input=("\n".join(sorted(sha)) + "\n").encode(),
                stdout=stream,
                check=True,
            )
        subprocess.run([str(TMP / "lex"), folder, str(queries), str(out)], check=True)


if __name__ == "__main__":
    subprocess.run(
        ["g++", "-std=c++17", "-O3", "../lex.cpp", "-o", str(TMP / "lex")], check=True
    )
    tag = sys.argv[1] if len(sys.argv) > 1 else "views"
    for repo in repos:
        rank(repo, TMP / (tag + ".tsv"), TMP / (tag + "-" + repo + ".tsv"))
