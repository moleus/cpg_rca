import csv, io, subprocess
from .report import by_key, save

revision = "caca0d9cbe21b7b817a0a6fa032ba246c1e95016"


def audit():
    def peer(path):
        data = subprocess.check_output(
            ["git", "show", revision + ":research/rca-evidence/" + path + ".csv"],
            text=True,
        )
        return list(csv.DictReader(io.StringIO(data)))

    records = []
    for path in [
        "hard/signals",
        "hard/patches",
        "quality/catalog",
        "quality/atlas_reserve",
    ]:
        peer_rows = peer(path)
        keys = {r["issue"] for r in peer_rows}
        assert len(keys) == len(peer_rows)

        def values(data, fields):
            return {r[f] for r in data for f in fields if r.get(f)}

        for group in ("fourth", "fifth", "sixth"):
            rows = by_key(group + "-pairs")
            counts = {}
            for name, cols in [
                ("projects", ["repo"]),
                ("digests", ["fields_sha256"]),
                ("revisions", ["parent", "fix"]),
            ]:
                other = values(peer_rows, cols)
                counts[name] = len(values(rows.values(), cols) & other) if other else ""
            records.append(
                dict(
                    revision=revision,
                    source=path,
                    dataset=group,
                    n=len(rows),
                    peer_rows=len(peer_rows),
                    keys=len(keys & rows.keys()),
                    **counts,
                )
            )
    save("sixth-lineage", records)


if __name__ == "__main__":
    audit()
