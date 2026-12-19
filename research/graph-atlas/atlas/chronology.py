from datetime import datetime
import subprocess
from .data import rows, root, queries, cohort, source
from .archive import write


def main():
    other = list(rows(source.parent / "deep/sample.csv"))
    assert len(other) == len({r["key"] for r in other}) == 2242
    cases = {r["issue"]: r for r in rows(source / "cases.csv")}
    foreign = set()
    for row in other:
        r = cases[row["key"]]
        assert r["parent"] == row["parent"] and r["repository"] == row["repo"]
        foreign.update([row["key"], r["fix"], r["parent"], row["repo"]])
    fields = queries()
    data = []
    for repo in ["kafka", "zookeeper", "flink"]:
        for r in cohort(repo):
            k = r["issue"]
            assert not foreign.intersection([repo, k, r["parent"], r["fix"]])
            created = datetime.fromisoformat(fields[k]["created"])
            assert created.utcoffset() is not None
            pa, fx = subprocess.check_output(
                [
                    "git",
                    "-C",
                    str(root / (repo + ".git")),
                    "show",
                    "-s",
                    "--format=%at %ct",
                    r["parent"],
                    r["fix"],
                ],
                text=True,
            ).splitlines()
            t = created.timestamp()
            data.append(
                dict(
                    issue=k,
                    project=repo,
                    parent_before=int(int(pa.split()[1]) < t),
                    author_before=int(int(fx.split()[0]) < t),
                    commit_before=int(int(fx.split()[1]) < t),
                )
            )
    write("chronology", data)


if __name__ == "__main__":
    main()
