import csv, io, subprocess
from collections import Counter
from .report import by_key, save

revision = "25a568016e54501afa7c9b6c54b2d547d6f6f51a"


def audit():
    def peer(name):
        data = subprocess.check_output(
            [
                "git",
                "show",
                revision + ":research/rca-evidence/quality/" + name + ".csv",
            ],
            text=True,
        )
        return list(csv.DictReader(io.StringIO(data)))

    full = peer("catalog")
    attached = peer("attachments/inventory")
    matched = peer("attachments/ranks")
    index = {r["issue"]: r for r in full}
    assert len(index) == len(full)
    members = {r["issue"] for r in attached}
    assert members <= index.keys() and {r["issue"] for r in matched} <= members
    record = []
    for group in ("fourth", "fifth"):
        rows = by_key(group + "-pairs")
        for table, data in [
            ("catalog", full),
            ("attachments", attached),
            ("matched", matched),
        ]:
            keys = {r["issue"] for r in data}
            shared = keys & rows.keys()

            def values(rs, fields):
                return {r[f] for r in rs for f in fields}

            counts = Counter()
            for field, cols in [
                ("revisions", ["parent", "fix"]),
                ("digests", ["fields_sha256"]),
                ("projects", ["repo"]),
            ]:
                counts[field] = len(
                    values(rows.values(), cols) & values([index[k] for k in keys], cols)
                )
            record.append(
                dict(
                    revision=revision,
                    dataset=group,
                    n=len(rows),
                    peer=table,
                    peer_rows=len(data),
                    issues=len(shared),
                    **counts,
                )
            )
    save("fifth-lineage", record)


if __name__ == "__main__":
    audit()
