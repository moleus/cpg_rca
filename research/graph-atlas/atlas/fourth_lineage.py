import csv, io, subprocess
from collections import Counter
from .report import read, save

revision = "4d42f7c2bb52ee56e1292ed628fae5ccc7e159f5"


def compare():
    earlier = []
    summary = []
    for src in ("deep", "quality"):
        data = subprocess.check_output(
            [
                "git",
                "show",
                revision + ":research/rca-evidence/" + src + "/catalog.csv",
            ],
            text=True,
        )
        rows = list(csv.DictReader(io.StringIO(data)))
        fields = ["repo", "parent", "fix", "fields_sha256"]
        prior = {r["issue"]: r for r in rows}
        assert len(rows) == len(prior)
        if earlier:
            assert set(earlier) <= prior.keys()
            assert all(
                all(prior[k][f] == r[f] for f in fields) for k, r in earlier.items()
            )
        earlier = prior
        for dataset in ("next", "fourth"):
            sample = read(dataset + "-pairs")
            matches = Counter()
            for r in sample:
                item = prior.get(r["issue"])
                if item:
                    matches["issue"] += 1
                    for k in fields:
                        matches[k] += int(r[k] == item[k])

            def intersection(fields):
                a, b = [{r[k] for k in fields for r in ls} for ls in (rows, sample)]
                return len(a & b)

            summary.append(
                dict(
                    revision=revision,
                    catalog=src,
                    rows=len(rows),
                    dataset=dataset,
                    n=len(sample),
                    shared_projects=intersection(["repo"]),
                    shared_ids=matches["issue"],
                    shared_revisions=intersection(["fix", "parent"]),
                    shared_digests=intersection(["fields_sha256"]),
                    same_parent=matches["parent"],
                    same_fix=matches["fix"],
                    same_fields=matches["fields_sha256"],
                )
            )
    save("fourth-lineage", summary)


if __name__ == "__main__":
    compare()
