"""Audit widening independently of the learner. Input includes ranks only; targets join here."""

from common_h import TEMP, table, indexed, jsondata, read, write, by
import gzip, numpy as np, sys
from model import positive

tags = ["bm", "file", "forward", "reverse", "both", "rewire"]
names = [m + s for m in tags for s in ("", "_mask")]


def parse(path):
    with gzip.open(path, "rb") as f:
        line = next(f)
        while line:
            assert line.startswith(b"@ ")
            _, key, total, *nums = line.decode().split()
            block = bytearray()
            for line in f:
                if line.startswith(b"@ "):
                    break
                block.extend(line)
            else:
                line = None
            a = np.fromstring(bytes(block), sep=" ", dtype=np.int32).reshape(
                -1, len(names) + 2
            )
            assert np.array_equal(
                np.count_nonzero(a[:, 2:], axis=0), list(map(int, nums))
            )
            yield key, int(total), a


def compute(repos):
    ans = indexed(jsondata("answers"))
    old = indexed(read("ledger.csv"))
    collection = []
    for repo in repos or by(
        [x for x in table("sample.csv") if x["split"] != "dev"], "repo"
    ):
        for k, total, a in parse(TEMP / (repo + ".wide.gz")):
            r = old[k]
            assert int(r["bodies"]) == total
            g = positive(ans[k])
            z = np.zeros(len(a), dtype=bool)
            for i, j in g:
                z |= (a[:, 0] == i) & (a[:, 1] == j)
            data = dict(
                issue=k, repo=repo, split=r["split"], cohort=r["cohort"], pool=r["pool"]
            )
            selected = a[z, 2:]
            scores = {
                name: int(x[x > 0].min()) if np.any(x) else 0
                for name, x in zip(names, selected.T)
            }
            assert (scores["bm"] if scores["bm"] <= 350 else 0) == int(r["diag"]), k
            costs = {}
            for name, x in zip(names, a[:, 2:].T):
                for budget in [100, 350, 500, 1000, 2000, 3000]:
                    costs[name + "_" + str(budget)] = int(
                        np.sum((x > 0) & (x <= budget))
                    )
                costs[name + "_equal"] = int(np.sum((x > 0) & (x <= int(r["pool"]))))
            collection.append(dict(**data, **scores, **costs))
        print(repo, len(collection), flush=True)
    if not repos:
        assert len(collection) == 2060
    write("wide.csv" if not repos else TEMP / "test_wide.csv", collection)


if __name__ == "__main__":
    compute(sys.argv[1:])
