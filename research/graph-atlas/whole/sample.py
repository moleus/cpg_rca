"""Balance the follow-up by repository and freeze the sample independently of outcomes."""

import csv
import hashlib
from collections import defaultdict
from pathlib import Path


def sampled(rows):
    by = defaultdict(list)
    for r in rows:
        key = r["issue"]
        h = hashlib.sha256(("whole-replay/control-1/" + key).encode()).hexdigest()
        by[r["repo"]].append((h, key, r["parent"]))
    return [(repo, k, p, h) for repo in sorted(by) for h, k, p in sorted(by[repo])[:3]]


def inputs():
    with Path("results/control-sample.csv").open() as f:
        return list(csv.DictReader(f))


def ids():
    return [x["issue"] for x in inputs()]


if __name__ == "__main__":
    from source import cases

    data = sampled(r for r in cases() if r["cohort"] == "past")
    assert len(data) == 89 and len({r[0] for r in data}) == 34
    path = Path("results/control-sample.csv")
    if path.exists():
        assert [tuple(r.values()) for r in inputs()] == data
    else:
        with path.open("w", newline="") as stream:
            out = csv.writer(stream, lineterminator="\n")
            out.writerow(["repo", "issue", "parent", "selection_hash"])
            out.writerows(data)
    print(" ".join(ids()))
