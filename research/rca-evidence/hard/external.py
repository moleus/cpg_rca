"""Reconcile retrospective labels from the companion experiment. No external cases enter training."""

from common_h import all_rows, write
import io, csv, subprocess

REV = "b534a19ed61d092696f66e5c8d01c4e89bf665cf"


def peer(name):
    data = subprocess.check_output(
        ["git", "show", REV + ":research/graph-atlas/results/" + name + ".csv"]
    )
    return list(csv.DictReader(io.StringIO(data.decode())))


def generate():
    remaining = {r["issue"]: r for r in all_rows() if r.get("audited") != "1"}
    records = []
    for batch in [
        "systems",
        "storage",
        "batch",
        "services",
        "dataapps",
        "frameworks",
        "brokers",
    ]:
        filename = "changes-brokers" if batch == "brokers" else "stages-" + batch
        data = peer(filename)
        for r in data:
            k = r["issue"]
            if k not in remaining:
                continue
            base = remaining.pop(k)
            assert base["repo"] == r["repo"]
            records.append(
                dict(
                    issue=k,
                    repo=r["repo"],
                    source=filename,
                    peer_scope=r["scope"],
                    peer_tags=r["delta_tags"],
                    peer_hypothesis=r["hypothesis"],
                    peer_stage=r["stage"],
                )
            )
    assert not remaining and len(records) == 1205, len(remaining)
    write("atlas.csv", sorted(records, key=lambda r: r["issue"]))


if __name__ == "__main__":
    generate()
