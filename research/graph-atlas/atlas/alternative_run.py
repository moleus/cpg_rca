"""Full-graph projection and immutable per-parent receipts. Roots never use labels."""

import base64
import csv
import gzip
import hashlib
import json
import lzma
import os
import sys
import time
from collections import defaultdict
from pathlib import Path

assert __debug__ and not any(
    os.getenv(k) for k in ("WHOLE_SWAP", "WHOLE_PLACEBO", "ATLAS_ORDER_ALL")
)
out = Path(os.environ["ALT_RUN"])
classes = out / "classes"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def pairs(original):
    items = defaultdict(list)
    with (
        open("results/caller-lines.tsv")
        if original
        else gzip.open("results/site-pairs.tsv.gz", "rt")
    ) as stream:
        for r in csv.DictReader(stream, delimiter="\t"):
            items[r["issue"]].append(
                [r["stem"], r["method"], int(r["line"]), r["callee"], int(r["count"])]
            )
    return items


def key(s):
    return s.rsplit(":", 1)[0].split("/")[-1][:-5], s.rsplit(" ", 1)[1]


class Capture:
    def __init__(self, records, requested=None):
        self.wanted = {tuple(r[:2]) for r in records}
        self.requested = requested
        self.calls = []
        self.owners = {}
        self.paths = []
        self.rows = []
        self.file_counts = {}
        self.coord = None
        self.hash = hashlib.sha256()

    def __call__(self, line):
        tag = line[:1]
        if tag == b"B":
            if self.requested is None or int(line.split(b"\t", 3)[2]) in self.requested:
                self.paths.append(line)
        elif tag == b"R":
            self.hash.update(line)
            _, i, name, role, _prod = line.decode().rstrip("\n").split("\t")
            if self.wanted and key(name) in self.wanted:
                self.owners[i] = [name, int(role)]
            if self.requested is not None and int(i) in self.requested:
                self.rows.append([int(i), name, int(role)])
        elif tag == b"F":
            r = line.decode().split("\t")
            self.file_counts[r[1]] = int(r[4])
        elif tag == b"K":
            _, p, m, n, a, b, v = line.decode().split("\t")
            self.calls.append([int(p), int(m), n, int(a), int(b), int(v)])
        elif tag == b"Y":
            _, nf, n, data = line.rstrip(b"\n").split(b"\t")
            self.coord = base64.b64decode(data, validate=True)
            self.nf, self.n = int(nf), int(n)

    def finish(self, stats, files):
        assert self.n == stats["sourceInvocations"] == sum(self.file_counts.values())
        assert self.nf == len(files) - stats.get("moduleDescriptors", 0)
        assert not stats["siteMissing"] and not stats["operandMismatch"]
        assert stats["checkedArguments"] == stats.get("edge_argument", 0)
        assert stats["checkedReturns"] == stats.get("edge_return", 0)
        assert stats.get("scannedSites", 0) + stats["unvisitedSites"] == self.n
        assert all(str(c[1]) in self.owners for c in self.calls)
        return {
            "stats": stats,
            "calls": sorted(self.calls),
            "owners": self.owners,
            "rows": self.rows,
            "inventory_sha": self.hash.hexdigest(),
            "units": self.nf,
            "coord_sha": sha(self.coord),
            "counts_sha": sha(json.dumps(sorted(self.file_counts.items())).encode()),
        }


def seeds_for(seeds, records, original):
    lines = list(seeds["lines"])
    if original:
        lines.append("@original")
    for s, m, n, c, _ in records:
        lines.append(f"@pair\t{s}\t{m}\t{n}\t{c}")
    return dict(seeds, lines=lines)


def check_original(rec, d):
    roles = {p["owner"]: (p["method"], p["mode"]) for p in d["paths"]}
    targets = {t["method"]: t for t in d["targets"]}
    assert len(rec.rows) == len(roles) == len(targets)
    paths = {}
    for line in rec.paths:
        _, ch, i, l, flags, v, *rest = line.decode().strip().split("\t")
        ch, i, l, flags, v = map(int, (ch, i, l, flags, v))
        if ch < 4:
            ids = list(map(int, rest[0].split()))
            assert len(ids) == l + 1 and ids[0] == v
            assert bool(flags & 8) == (len(set(ids)) != len(ids))
        assert (i, ch) not in paths
        paths[i, ch] = (l, flags, rest)
    for i, name, role in rec.rows:
        t = targets[name]
        assert roles[i][0] == name and t["role"] == role
        for j, k in enumerate(("values", "receiver")):
            l, flags, route = paths.get((i, j), (-1, 0, []))
            assert t["deep_" + k] == l and t[k] == (l if l <= 24 else -1)
            if t[k] > 0:
                old = next(p for p in d["paths"] if p["owner"] == i and p["mode"] == k)
                assert [z["id"] for z in old["paths"]["shortest"]] == list(
                    map(int, route[0].split())
                )
            if role == 0:
                a = paths.get((i, j + 2), (-1,))[0]
                assert a < 0 or 0 < l <= a
                if not flags & 4:
                    assert l == a
    return True


def fingerprint():
    return sha(
        b"".join(
            hashlib.sha256(f.read_bytes()).digest()
            for f in sorted(classes.glob("*.class"))
        )
    )


def put(folder, k, rec, storage):
    data = b"".join(storage.paths)
    rec.update(path_sha=sha(data))
    for ext, raw in (("coords", storage.coord), ("walks", data)):
        p = folder / (k + "." + ext + ".xz")
        enc = lzma.compress(raw, preset=1)
        p.write_bytes(enc)
        assert lzma.decompress(p.read_bytes()) == raw
    tmp = folder / (k + ".tmp")
    tmp.write_text(json.dumps(rec, sort_keys=True, separators=(",", ":")))
    tmp.replace(folder / (k + ".json"))


def get(folder, k, stamp):
    path = folder / (k + ".json")
    if not path.exists():
        return None
    d = json.loads(path.read_bytes())
    assert d["stamp"] == stamp
    for ext, label in (("coords", "coord_sha"), ("walks", "path_sha")):
        assert (
            sha(lzma.decompress((folder / (k + "." + ext + ".xz")).read_bytes()))
            == d[label]
        )
    return d


def main():
    from . import original_witness as w

    lane, heap = map(int, sys.argv[3:5])
    jobs, _ = w.inputs()
    first = w.fingerprint()
    histories = {k: w.checkpoint(job, first) for k, job in jobs.items()}
    assert sum(len(s["targets"]) for s in histories.values()) == 972
    print("verified 271 pinned graph receipts and 972 labels", flush=True)
    records = pairs(True)
    tag = fingerprint()
    folder = out / "original"
    folder.mkdir(exist_ok=True)
    os.environ["WHOLE_CLASSES"] = str(classes)
    batch = []
    order = sorted(jobs, key=lambda k: -int(jobs[k]["summary"]["nodes"]))
    if lane == 0:
        batch = ["ZOOKEEPER-1069", "FLINK-15308"]
    else:
        weights = [int(jobs[k]["summary"]["nodes"]) ** 0.89 for k in order]
        total = sum(weights)
        load = 0
        for k, wt in zip(order, weights):
            if min(3, int(load * 3 / total) + 1) == abs(lane):
                batch.append(k)
            load += wt
        if lane < 0:
            batch.reverse()
    if len(sys.argv) > 5:
        batch = [k for k in batch if k in set(sys.argv[5:])]
    worker = w.full.coverage.Worker(heap=heap, cpus=1)
    try:
        for idx, k in enumerate(batch, 1):
            t = time.monotonic()
            job, d = jobs[k], histories[k]
            stamp = sha(json.dumps([job["stamp"], records[k], tag]).encode())
            saved = get(folder, k, stamp)
            if saved is None:
                files = w.orig.ninth_graph.sources(job["row"])
                capture = Capture(records[k], {p["owner"] for p in d["paths"]})
                seeds = seeds_for(job["seeds"], records[k], True)
                stats = worker.run(files, seeds, w.orig.ninth_graph.prod, capture)
                rec = capture.finish(stats, files)
                for key in (
                    "digest",
                    "methods",
                    "nodes",
                    "edges",
                    "parsed",
                    "logs",
                    "frameCalls",
                    "sourceInvocations",
                    "unvisitedSites",
                    "edge_argument",
                    "edge_return",
                    "diagnostics",
                    "syntax",
                ):
                    assert str(stats.get(key, 0)) == str(job["summary"][key]), (k, key)
                assert check_original(capture, d)
                rec.update(
                    issue=k,
                    stamp=stamp,
                    classes=tag,
                    input=job["stamp"],
                    manifest=job["row"]["java_manifest_sha256"],
                )
                put(folder, k, rec, capture)
                del files, capture
                saved = get(folder, k, stamp)
                assert rec == saved
            s = saved["stats"]
            print(
                idx,
                len(batch),
                k,
                s["nodes"],
                s["pairRoots"],
                round(time.monotonic() - t, 2),
                flush=True,
            )
    finally:
        worker.close()


if __name__ == "__main__":
    main()
