from .sets import collection
import os, pickle, zlib
from .fresh import projects, cache
from .data import rows
from .typed import base, repo, sg, tree
import subprocess


def prepare():
    selected = [
        r
        for r in rows("results/" + collection(repo) + "-pairs.csv")
        if r["repo"] == repo
    ]
    head = dict(projects.values())[repo]
    history = set(
        subprocess.check_output(
            ["git", "-C", str(cache / (repo + ".git")), "rev-list", head], text=True
        ).splitlines()
    )
    os.chdir(base)
    db = sg.store(repo)
    b = sg.Blobs(repo)
    seen = {r[0] for r in db.execute("select h from files")}
    for i, r in enumerate(selected):
        assert r["fix"] in history
        files = tree(r["parent"])
        batch = []
        for h in sorted(set(files.values()) - seen):
            parsed = sg.parsefile(b.get(h))
            batch.append((h, zlib.compress(pickle.dumps(parsed), 1)))
        with db:
            db.executemany("insert into files values (?,?)", batch)
        seen.update(files.values())
        if i % 20 == 0:
            print(repo, i, len(seen), flush=True)
    b.close()
    print(repo, len(selected), len(seen), flush=True)


if __name__ == "__main__":
    prepare()
