from collections import Counter
from .data import root, rows
from .report import read, save


def audit():
    path = root / "research/rca-evidence/deep/fresh"
    sample = {r["key"]: r for r in rows(path / "sample.csv")}
    cohort = {r["issue"]: r for r in rows(path / "cases.csv")}
    out = []
    for r in read("external-pairs"):
        k = r["issue"]
        ref = cohort.get(k, {})
        out.append(
            dict(
                issue=k,
                repo=r["repo"],
                same_key=int(k in cohort),
                same_parent=int(ref.get("parent") == r["parent"]),
                same_fix=int(ref.get("fix") == r["fix"]),
                same_fields=int(ref.get("fields_sha256") == r["fields_sha256"]),
                in_sample=int(k in sample),
            )
        )
    print(
        len(cohort),
        len(sample),
        Counter((r["repo"], *list(r.values())[2:]) for r in out),
    )
    save("peer-overlap", out)


if __name__ == "__main__":
    audit()
