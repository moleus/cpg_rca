"""Extract and recheck call-site IDs from a separate TOMEE-4295 dump."""

import json
from pathlib import Path

from score import save
from source import cases, prod, sources
from verify import read, tsv
from worker import Worker, roots

key = "TOMEE-4295"
folder = Path("results")
expected = next(
    r
    for r in read(folder / "new-build.csv")
    if r["scope"] == "all" and r["issue"] == key
)
truth = next(
    r
    for r in tsv(folder / "new-paths.tsv.gz")
    if r["scope"] == "all" and r["mode"] == "receiver" and r["issue"] == key
)
points = json.loads(truth["path"])
labels = [int(p.split("@")[0]) for p, h in points]
wanted = {
    (a, b): h for a, b, (_, h) in zip(labels[:-1], labels[1:], points[:-1], strict=True)
}


class Extract:
    def __init__(self):
        self.edges = 0
        self.tags = {}
        self.calls = {}
        self.resolved = {}
        self.owners = {}
        self.actual = {}
        self.methods = {}
        self.seen = {}

    def write(self, line):
        if line[0] not in b"NIEMC":
            return
        r = line.rstrip(b"\n").decode().split("\t")
        if r[0] == "I":
            assert self.edges + 1 == int(r[1])
            self.tags[int(r[1])] = int(r[2])
        if r[0] == "N":
            i = int(r[1])
            if r[5] == "call" or i in labels:
                self.actual[i] = f"{i}@{r[2]}:{r[3]}/{r[5]}/{r[6]}"
                self.owners[i] = int(r[4])
        if r[0] == "E":
            self.edges += 1
            pair = int(r[1]), int(r[2])
            if pair in wanted and r[3] == wanted[pair]:
                assert pair not in self.seen
                self.seen[pair] = self.edges
        if r[0] == "M":
            self.methods[int(r[1])] = r[2]
        if r[0] == "C":
            self.resolved[int(r[3])] = int(r[2])

    def audit(self):
        assert self.seen.keys() == wanted.keys()
        pending = []
        rows = []
        for pair in reversed(list(wanted)):
            a, b = pair
            op = wanted[pair]
            e = self.seen[pair]
            site = self.tags.get(e, 0)
            assert bool(site) == (op in ("argument", "return"))
            required = 0
            if op == "return":
                assert site == b
                pending.append(site)
            if op == "argument" and pending:
                required = pending.pop()
            if op in ("store", "load"):
                pending.clear()
            assert self.actual[a] == points[labels.index(a)][0]
            assert self.actual[b] == points[labels.index(b)][0]
            rows.append(
                {
                    "edge": e,
                    "source": self.actual[a],
                    "target": self.actual[b],
                    "kind": op,
                    "caller": self.methods[self.owners[site]] if site else "",
                    "callee": self.methods[self.resolved[site]] if site else "",
                    "call": self.actual.get(site, ""),
                    "expected": self.actual.get(required, ""),
                    "conflict": int(bool(required and required != site)),
                }
            )
        assert any(r["conflict"] for r in rows)
        return list(reversed(rows))


def main():
    row = next(r for r in cases() if r["issue"] == key)
    files, _ = sources(row)
    x = Extract()
    w = Worker(heap=3400, cpus=1, detail=True)
    try:
        g = w.run(files, roots(key), prod, x.write, dump=True)
    finally:
        w.close()
    assert (
        g["digest"] == expected["digest"]
        and g["edges"] == x.edges
        and g["tagged"] == len(x.tags)
    )
    rows = x.audit()
    save(folder / "tomee-site.csv", rows)
    print(g["digest"], len(rows), sum(r["conflict"] for r in rows))


if __name__ == "__main__":
    main()
