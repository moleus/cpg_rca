import csv, io, subprocess, gzip
from .report import by_key, save

revision = "152337c3f85d616ad6dc585877a21825e92f8f5e"


def audit(dataset="seventh"):
    def peer(path):
        ext = ".csv.gz" if path == "hard/catalogue" else ".csv"
        data = subprocess.check_output(
            ["git", "show", revision + ":research/rca-evidence/" + path + ext],
        )
        if ext.endswith(".gz"):
            data = gzip.decompress(data)
        return list(csv.DictReader(io.StringIO(data.decode())))

    records = []
    for path in [
        "hard/catalogue",
        "hard/attached",
        "hard/stack_exposure",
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

        for group in ("fourth", "fifth", "sixth", "seventh") + (
            () if dataset == "seventh" else (dataset,)
        ):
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
    assert all(
        not any(r[k] for k in ("keys", "projects", "revisions", "digests"))
        for r in records
        if r["dataset"] == dataset
    )
    save(dataset + "-lineage", records)


if __name__ == "__main__":
    audit()
