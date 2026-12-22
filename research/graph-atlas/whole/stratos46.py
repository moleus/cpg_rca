"""Blinded-order replay for one known success. This is a retrospective case study."""
import csv
import sys
from hashlib import sha256
from pathlib import Path

import numpy as np
from whole.choice import worst
from whole.operations46 import ACTION, name, score
from whole.replay46 import batches, ROOT, table

K = "STRATOS-956"


def audit(methods):
    for k, rows, order, base in batches("twentyfirst", methods):
        if k != K:
            continue
        assert sha256("".join("\t".join(r[:3]) + "\n" for r in rows).encode()).hexdigest() == order
        assert len(rows) == 17955 and np.array_equal(worst(-base), base)
        roots = {r[1]: name(r[2]) for r in rows if r[1].isdigit() and int(r[15]) & 1}
        assert set(roots) == {"2874", "7405"}
        flags, values = score(rows, base)
        eligible = {i: name(r[2]) for i, r in enumerate(rows)
                    if r[1].isdigit() and r[3] == "1" and r[15] == "0"}
        full = {a: worst(v) for a, v in values.items()}
        for arm, channel in zip(("literal", "operation", "object"), range(3), strict=True):
            for source in ("both", *sorted(roots)):
                for mode in ("original", "unordered", "swapped"):
                    mark = np.zeros(len(rows), dtype=np.int64)
                    for i, (path, words) in eligible.items():
                        if not words:
                            continue
                        for ident, (other, origin) in roots.items():
                            if path == other or (source != "both" and source != ident):
                                continue
                            v, u = words[0], origin[0]
                            if arm == "literal" and v != u:
                                continue
                            if arm == "operation" and ACTION.get(v, v) != ACTION.get(u, u):
                                continue
                            n = min(len(words), len(origin))
                            x, y = words[1:n], origin[1:n]
                            if mode == "unordered":
                                x, y = sorted(x), sorted(y)
                            if mode == "swapped":
                                y = (y[1], y[0]) + y[2:]
                            if x == y:
                                mark[i] = 1
                    ranks = worst((len(rows) + 1) * mark - base)
                    if source == "both" and mode == "original":
                        assert np.array_equal(mark, flags[channel]) and np.array_equal(ranks, full[arm])
                    fields = {}
                    for ident in ("398", "1308"):
                        j, = [i for i, r in enumerate(rows) if r[1] == ident]
                        fields["flag_" + ident] = int(mark[j])
                        fields["rank_" + ident] = int(ranks[j])
                    yield dict(issue=k, root=source, verb=arm, order=mode, promoted=int(mark.sum()), **fields)
        for e in table(ROOT / "operations46/twentyfirst-edits.csv"):
            if e["issue"] == k:
                j, = [i for i, r in enumerate(rows) if r[1] == e["id"]]
                assert base[j] == int(e["registered"])
                assert all(rank[j] == int(e[model]) for model, rank in full.items())
        return
    raise AssertionError(K)


if __name__ == "__main__":
    assert __debug__ and len(sys.argv) == 2
    data = list(audit(Path(sys.argv[1])))
    writer = csv.DictWriter(sys.stdout, fieldnames=data[0], lineterminator="\n")
    writer.writeheader()
    writer.writerows(data)
