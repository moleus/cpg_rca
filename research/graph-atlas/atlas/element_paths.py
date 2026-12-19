"""Replay state propagation independently of the frozen ranking and compiler cache."""

import csv
import gzip
import hashlib
import json
import lzma
import os
import sys
from collections import Counter, defaultdict
from itertools import groupby
from pathlib import Path

from . import overlay
from .ninth_graph import by_key, dest, observations, prod, sources, wave

modes = ("base", "dispatch", "elements", "capture", "both")
work = Path(os.environ["RUN"]) / "carriers" / wave
published = Path("whole/results") / wave


def probes():
    li = "java.util.List<Integer> "
    alloc = "new java.util.ArrayList<>();"
    ctor = (
        "static class A {final Integer x; final B b; A(){%s} "
        "Integer getX(){return x;}} static class B {final Integer v; B(A a){v=a.getX();}}"
    )
    read = "Integer v=new A().b.v;error(v==null ? 7 : v);"
    cases = [
        ("insert", "", f"{li}a={alloc}a.add(origin());error(a.get(0));", True),
        (
            "bulk",
            f"static {li}make(){{{li}a={alloc}a.add(origin());return a;}}",
            f"{li}b={alloc}b.addAll(make());for(int i:b)error(i);",
            True,
        ),
        (
            "other",
            "",
            f"{li}a={alloc}{li}b={alloc}a.add(origin());b.add(0);error(b.get(0));",
            False,
        ),
        ("size", "", f"{li}a={alloc}a.add(origin());error(a.size());", False),
        ("late", "", f"{li}a={alloc}a.add(7);error(a.get(0));a.add(origin());", False),
        (
            "overwritten",
            "",
            f"{li}a={alloc}a.add(origin());a.clear();a.add(7);error(a.get(0));",
            False,
        ),
        ("early", ctor % "b=new B(this);x=origin();", read, False),
        ("ready", ctor % "x=origin();b=new B(this);", read, True),
    ]
    worker = overlay.Capture(heap=768, cpus=1, detail=True)
    records = []
    try:
        for case in cases:
            r = overlay.inspect(worker, *case)
            rows = worker.rows
            (origin,) = [t[1] for t in rows if t[0] == "R" and t[2].endswith(" origin")]
            table = {t[1]: list(map(int, t[2:])) for t in rows if t[0] == "DIST"}
            r.update(zip(modes, table.get(origin, [-1] * len(modes)), strict=True))
            r["before_init"] = sum(t[0] == "EARLY" for t in rows)
            r["false_positive"] = int(r["both"] > 0 and not r["changed"])
            records.append(r)
    finally:
        worker.close()
    overlay.save(work / "probes.csv", records)
    for r in records:
        k = r["probe"]
        assert r["before_init"] == int(k == "early"), k
        if k in {"insert", "bulk"}:
            assert r["base"] < 0 and r["elements"] > 0, k
        if k in {"other", "late", "size"}:
            assert r["both"] < 0, k
        if k == "ready":
            assert r["both"] > 0 and r["changed"] == 1
        if k in {"early", "overwritten"}:
            assert r["changed"] == 0


def run():
    keys = [
        r["issue"] for r in overlay.read(dest / "eligibility.csv") if int(r["primary"])
    ]
    assert len(set(keys)) == len(keys) == (32 if wave == "ninth" else 41)
    # Replay the two mechanism checks first. Order has no effect on evaluation.
    keys.sort(key=lambda k:k not in {"GOBBLIN-905","FALCON-1402"})
    cases = by_key(wave + "-census")
    classes = Path(os.environ["WHOLE_CLASSES"])
    sha = hashlib.sha256()
    for c in sorted(classes.glob("*.class")):
        sha.update(hashlib.sha256(c.read_bytes()).digest())
    worker = overlay.Worker(heap=3072, cpus=1)
    try:
        for i, key in enumerate(keys, 1):
            row = cases[key]
            seeds = observations(key, "prior")
            ref = json.loads((dest / "graphs-prior" / (key + ".all.json")).read_bytes())
            assert (
                ref["parent"] == row["parent"]
                and ref["manifest"] == row["java_manifest_sha256"]
            )
            assert (
                ref["roots_sha256"]
                == hashlib.sha256(
                    json.dumps(seeds, sort_keys=True).encode()
                ).hexdigest()
            )
            identity = {
                k: ref[k]
                for k in (
                    "parent",
                    "manifest",
                    "roots_sha256",
                    "parsed",
                    "methods",
                    "digest",
                    "nodes",
                    "edges",
                )
            }
            identity.update(issue=key, classes=sha.hexdigest())
            info = work / (key + ".json")
            data = work / (key + ".tsv.gz")
            if info.exists() and data.exists():
                old = json.loads(info.read_bytes())
                if (
                    identity.items() <= old.items()
                    and old["sha256"] == hashlib.sha256(data.read_bytes()).hexdigest()
                ):
                    continue
            raw = bytearray()

            def emit(line, buf=raw):
                if line.startswith((b"DIST\t", b"EARLY\t", b"LINK\t")):
                    buf.extend(line)

            files = sources(row)
            stats = worker.run(files, seeds, prod, emit)
            assert stats["parsed"] == len(files) == int(row["regular_java"])
            for name in ("parsed", "methods", "digest", "nodes", "edges"):
                assert ref[name] == stats[name], (key, name)
            identity.update(
                element_edges=stats.get("overlay_element", 0),
                early_edges=stats.get("overlay_beforeInit", 0),
            )
            if stats.get("overlay_return",0):
                identity["factory_edges"]=stats["overlay_return"]
            data.write_bytes(gzip.compress(raw, mtime=0))
            identity.update(sha256=hashlib.sha256(data.read_bytes()).hexdigest())
            info.write_text(json.dumps(identity, sort_keys=True))
            print(
                wave,
                i,
                key,
                len(files),
                identity["element_edges"],
                identity["early_edges"],
                flush=True,
            )
    finally:
        worker.close()


def evaluate():
    ref = {
        r["issue"]: r
        for r in overlay.read(published / "prior-audit.csv")
        if int(r["primary"])
    }
    targets = defaultdict(set)
    for r in overlay.tsv(published / "targets.tsv.gz"):
        targets[r["issue"]].add(r["method"])
    builds, ranks = [], []
    with (
        lzma.open(published / "methods.tsv.xz", "rt") as f,
        overlay.zipped(work / "distances.tsv.gz") as out,
        overlay.zipped(work / "links.tsv.gz") as links,
    ):
        links.writerow(["issue","kind","from_node","from_method","from_line","to_node","to_method","to_line"])
        reader = csv.reader(f, delimiter="\t")
        headers = {name: i for i, name in enumerate(next(reader))}
        out.writerow(["issue", "id", *modes, "before_init"])
        for k, it in groupby(reader, lambda r: r[0]):
            if k not in ref:
                continue
            meta = json.loads((work / (k + ".json")).read_bytes())
            raw = (work / (k + ".tsv.gz")).read_bytes()
            assert (
                meta["issue"] == k and meta["sha256"] == hashlib.sha256(raw).hexdigest()
            )
            assert meta["digest"] == ref[k]["digest"]
            builds.append(meta)
            dist, early = {}, set()
            edge_count=Counter()
            for line in gzip.decompress(raw).decode().splitlines():
                kind, index, *rest = line.split("\t")
                if kind == "LINK":
                    assert index in {"element","beforeInit","factory"} and len(rest)==6
                    edge_count[index]+=1
                    links.writerow([k,index,*rest])
                elif kind == "EARLY":
                    early.add(index)
                else:
                    assert kind == "DIST" and index not in dist and len(rest) == len(modes)
                    dist[index] = list(map(int, rest))
            assert edge_count["element"]==meta["element_edges"] and edge_count["beforeInit"]==meta["early_edges"]
            assert edge_count["factory"]==meta.get("factory_edges",0)
            rows = list(it)
            assert len(rows) == int(ref[k]["pool"])
            ids = {r[1] for r in rows}
            assert len(ids) == len(rows) and dist.keys() <= ids and early <= ids
            counts = Counter(r[2] for r in rows)
            truth = {r[1] for r in rows if r[2] in targets[k] and counts[r[2]] == 1}
            assert len(truth) == int(ref[k]["mapped"]) > 0
            prior = {r[1]: float(r[4] or 0) for r in rows}
            for r in rows:
                d = dist.get(r[1], [-1] * len(modes))
                assert d[0] == int(r[headers["prior_deep_receiver"]]), (k, r[1])
                if r[1] in dist or r[1] in early:
                    out.writerow([k, r[1], *d, int(r[1] in early)])
            for j, mode in enumerate(modes):
                reached = {i: d[j] for i, d in dist.items() if d[j] > 0}
                scores = prior.copy()
                for i, d in reached.items():
                    scores[i] += 0.32 / (3 + d)
                cutoff = max(scores[i] for i in truth)
                rank = sum(v >= cutoff for v in scores.values())
                ranks.append(
                    {
                        "issue": k,
                        "mode": mode,
                        "reached": len(reached),
                        "targets": len(truth & reached.keys()),
                        "early": len(early),
                        "early_targets": len(early & truth),
                        "rank": rank,
                        "hit": int(rank <= 10),
                    }
                )
    assert len(builds) == len(ref) == (32 if wave == "ninth" else 41)
    assert len({r["classes"] for r in builds}) == 1 and len(ranks) == len(ref) * len(
        modes
    )
    assert {r["issue"] for r in builds} == ref.keys()
    overlay.save(work / "build.csv", builds)
    overlay.save(work / "ranks.csv", ranks)
    for mode in modes:
        group = [r for r in ranks if r["mode"] == mode]
        print(
            mode,
            len(group),
            sum(r["targets"] > 0 for r in group),
            sum(r["hit"] for r in group),
        )


if __name__ == "__main__":
    work.mkdir(parents=True, exist_ok=True)
    if len(sys.argv) == 2:
        overlay.build(carriers=True)
        probes()
        run()
    elif sys.argv[2:] == ["--probes"]:
        overlay.build(carriers=True)
        probes()
        sys.exit(0)
    elif sys.argv[2:] != ["--evaluate"]:
        raise ValueError("use cache path and optionally --probes or --evaluate")
    evaluate()
