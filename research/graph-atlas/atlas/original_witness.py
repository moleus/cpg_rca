"""Reconstruct the original 271 graphs and export independently checked paths.

From research/graph-atlas run python -Bm atlas.original_witness O SCRATCH build,
then run and tables. O is the archived full_roots/full_replay workspace.
"""

import argparse
import csv
import gzip
import hashlib
import json
import os
import subprocess
import sys
import time
from functools import cache
from pathlib import Path

assert __debug__ and not any(
    os.getenv(k) for k in ("WHOLE_SWAP", "WHOLE_PLACEBO", "ATLAS_ORDER_ALL")
)
work = Path(sys.argv[2]).resolve()
classes = work / "classes"
os.environ.update(
    RUN=str(work),
    WHOLE_CLASSES=str(classes),
    GIT_NO_LAZY_FETCH="1",
    GIT_NO_REPLACE_OBJECTS="1",
)
from . import full_replay as full
from . import variable_census as census

orig = full.original
root = full.root
base = Path("whole/results/full-roots")
pin = "fe1290845ba0f04d8c3078d90365deb353613efa"
modes = ("values", "receiver")
rules = ("shortest", "static", "static_simple", "instance", "instance_simple")
columns = [
    "id",
    "file",
    "line",
    "owner",
    "op",
    "name",
    "decl",
    "kind",
    "declaration_file",
    "declaration_line",
    "edge",
    "argument_site",
    "parallels",
    "call",
    "root",
    "state",
]
numeric = {
    "id",
    "line",
    "owner",
    "decl",
    "declaration_line",
    "argument_site",
    "parallels",
    "root",
    "state",
}
pilot = ["FLINK-16262", "FLINK-29816", "FLINK-9842", "ZOOKEEPER-1319"]
source_key = "V.java:2-2 source"


def pinned(name):
    return subprocess.check_output(
        ["git", "show", pin + ":research/graph-atlas/whole/" + name]
    )


def sha(data):
    return hashlib.sha256(data).hexdigest()


def compile_observer(labels):
    # Generate only scratch sources. Keep the historical Whole search and roles intact.
    classes.mkdir(exist_ok=True, parents=True)
    for name in ("VariableGraph", "Whole", "Coverage", "VariableCoverage"):
        if name == "Whole":
            text = pinned("Whole.java").decode()
            assert text.count("new Whole(") == 1
            text = text.replace("new Whole(", "new OriginalWitness(")
        else:
            text = Path(
                "runtime" if name == "VariableGraph" else "whole", name + ".java"
            ).read_text()
        assert text.count("final class " + name + " extends ") == 1
        (classes / (name + ".java")).write_text(
            text.replace(
                "final class " + name + " extends ", "class " + name + " extends "
            )
        )
    names = sorted({source_key}.union(*labels.values()))
    (classes / "keys.txt").write_text("".join(k + "\n" for k in names))
    subprocess.run(
        [
            "java",
            "-m",
            "jdk.compiler/com.sun.tools.javac.Main",
            "-proc:none",
            "-cp",
            classes,
            "-d",
            classes,
            *[
                classes / (k + ".java")
                for k in ("VariableGraph", "Whole", "Coverage", "VariableCoverage")
            ],
            *[
                Path("whole", k + ".java")
                for k in ("Detail", "Extra", "Placebo", "LoopLinks", "OriginalWitness")
            ],
        ],
        check=True,
    )


def read_csv(path):
    with path.open() as f:
        return list(csv.DictReader(f))


def strings(d):
    return {k: str(v) for k, v in d.items()}


def inputs():
    cases, old, labels = orig.observations()
    orig.ninth_graph.cache = root
    by_key = full.by_key
    proofs, prior = by_key("wrapped"), by_key("producer-study")
    ref = {r["issue"]: r for r in read_csv(base / "cases.csv")}
    gold = {k: [] for k in cases}
    for t in read_csv(base / "targets.csv"):
        gold[t["issue"]].append(t)
    counts = {
        r["issue"]: r
        for repo in ("flink", "zookeeper")
        for r in read_csv(base / (repo + "-roots.csv"))
    }
    assert list(ref) == list(cases) and counts.keys() == cases.keys()
    frozen = hashlib.sha256()
    for data in [
        Path(m.__file__).read_bytes()
        for m in (full, full.coverage, orig, orig.ninth_graph)
    ] + [
        pinned("worker.py"),
        Path("whole/source.py").read_bytes(),
        *[
            p.read_bytes()
            for p in sorted((root / "full-replay/classes").glob("*.class"))
        ],
    ]:
        frozen.update(hashlib.sha256(data).digest())
    jobs = {}
    for row in read_csv(full.coverage.base / "census.csv"):
        k = row["issue"]
        case = cases[k]
        blob = (root / "full-roots" / (k + ".json")).read_bytes()
        data = json.loads(blob)
        seed = data["seeds"]
        assert k == data["issue"] and case["parent"] == data["parent"] == row["parent"]
        assert row["repo"] == case["repo"] and row["nonregular_java"] == "0"
        assert data["sha"] == proofs[k]["desc_sha256"]
        assert counts[k] == dict(issue=k, repo=row["repo"], **strings(data["counts"]))
        for key, metric in [
            ("anchors", "logs"),
            ("stack", "stack"),
            ("lines", "lines"),
        ]:
            assert len(seed[key]) == len(set(seed[key])) == int(counts[k][metric])
            assert set(old[k][key]) <= set(seed[key])
        top = json.loads(prior[k]["producers_top"])
        saved = json.loads((root / "full-replay" / (k + ".json")).read_bytes())
        stamp = frozen.copy()
        stamp.update(
            json.dumps([row, case, data, labels[k], top], sort_keys=True).encode()
        )
        assert stamp.hexdigest() == saved["stamp"], ("full_replay fingerprint", k)
        assert strings(saved["summary"]) == ref[k]
        assert [strings(t) for t in saved["targets"]] == gold[k]
        assert [t["method"] for t in gold[k]] == labels[k]
        assert int(ref[k]["trace_strict"]) == int(
            bool(int(case["strict"]))
            and not (int(proofs[k]["method"]) or int(proofs[k]["fixed_method"]))
        )
        jobs[k] = {
            "row": row,
            "case": case,
            "seeds": seed,
            "labels": labels[k],
            "top": top,
            "summary": saved["summary"],
            "targets": saved["targets"],
            "input_sha": sha(blob),
            "stamp": saved["stamp"],
        }
    assert list(jobs) == list(cases) and len(jobs) == 271
    return jobs, labels


class Record(orig.Collect):
    def __init__(self, names):
        super().__init__(names)
        self.paths = {}
        self.starts = {}
        self.roots = {}

    def __call__(self, line):
        if line.startswith(b"W\t"):
            _, idx, j, rule, steps = line.decode().strip().split("\t")
            key = int(idx), modes[int(j)], rule
            assert key not in self.paths and rule in rules
            self.path = []
            self.paths[key] = (int(steps), self.path)
        elif line.startswith(b"J\t"):
            parts = line.decode().rstrip("\n").split("\t")[1:]
            self.path.append(
                {
                    k: int(n) if k in numeric else n
                    for k, n in zip(columns, parts, strict=True)
                }
            )
        else:
            if line.startswith(b"R\t"):
                f = line.split(b"\t", 10)
                if f[2] in self.by_name:
                    self.starts[int(f[1])] = list(map(int, f[10].split(b"\t")[1:4:2]))
                if f[9] != b"0":
                    self.roots[int(f[1])] = (f[2].decode(), int(f[9]))
            super().__call__(line)


def check_route(path, steps, owner, mode, rule, roots):
    assert -1 <= steps <= 24 and steps != 0 and len(path) == steps + 1
    if not path:
        return
    assert path[0]["owner"] == owner and path[0]["op"] in {
        "read",
        "write",
        "op",
        "literal",
        "local",
        "call",
    }
    assert path[-1]["root"] and path[-1]["edge"] == ""
    for i, p in enumerate(path):
        if p["root"]:
            assert roots[p["owner"]][1] & p["root"] == p["root"]
        assert p["edge"] not in ("voidReceiver", "indexedBuffer")
        if mode == "values":
            assert p["edge"] not in ("receiver", "unresolvedReceiver")
        assert bool(p["argument_site"]) == (p["edge"] == "argument")
        assert bool(p["parallels"]) == bool(p["edge"]) == (i < steps)
        if p["edge"] in ("store", "load"):
            a, b = path[i : i + 2]
            access, field = (a, b) if p["edge"] == "store" else (b, a)
            assert access["decl"] == field["id"] > 0 and access["kind"] == field["op"]
            assert access["op"] == ("read" if p["edge"] == "load" else "write")
    if rule == "shortest" or rule.endswith("_simple"):
        assert len({p["id"] for p in path}) == len(path)
    if rule != "shortest":
        (i,) = [j for j, p in enumerate(path) if p["state"] == 1]
        assert 0 < i < steps and path[i]["op"] == rule.split("_")[0]
        assert path[i - 1]["edge"] == "store" and path[i]["edge"] == "load"
        assert [p["state"] for p in path] == [2] * i + [1] + [0] * (steps - i)


def project(rec, targets):
    result = []
    for t in targets:
        name = t["method"]
        (owner,) = rec.by_name[name.encode()]
        assert rec.roles[owner] == t["role"]
        for j, mode in enumerate(modes):
            found = {}
            for rule in rules:
                steps, path = rec.paths[owner, mode, rule]
                check_route(path, steps, owner, mode, rule, rec.roots)
                if rule == "shortest":
                    assert steps == t[mode] and rec.starts[owner][j] == (
                        path[0]["id"] if path else 0
                    )
                elif steps > 0 and not t["role"]:
                    assert 0 < t[mode] <= steps
                if rule.endswith("_simple"):
                    raw = found[rule.split("_")[0]]
                    if path:
                        assert 0 < len(raw) <= len(path)
                    if len({p["id"] for p in raw}) == len(raw):
                        assert raw == path
                found[rule] = path
            result.append(
                {"method": name, "owner": owner, "mode": mode, "paths": found}
            )
    return result


def controls(worker):
    programs = {
        "static": ("static int f; void set(){ f=source(); }", "f"),
        "instance": ("int f; void set(){ f=source(); }", "f"),
        "shadow": ("static int f; void set(){ int f=source(); }", "f"),
        "shadow_instance": ("int f; void set(){ int f=source(); }", "f"),
        "other_id": (
            "static int f; static class B {static int f;} void set(){ B.f=source(); }",
            "f",
        ),
        "shortcut": ("static int f; void set(){ f=source(); }", "source()+f"),
        "cycle": (
            "static int f; int via(){return source()+f;} void set(){ f=via(); }",
            "via()",
        ),
        "detour": (
            "static int f; int via(){return source()+f;} void set(){ f=via(); } void alt(){ f= ~~~~~~~~~~source(); }",
            "via()",
        ),
        "limit": ("static int f; void set(){ f=source(); }", "~" * 18 + "f"),
        "outside": ("static int f; void set(){ f=source(); }", "~" * 19 + "f"),
    }
    out = []
    for name, (decl, expr) in programs.items():
        text = "\n".join(
            [
                "class V {",
                "int source(){return 9;}",
                "void error(int n){}",
                decl,
                "void observe(){error(" + expr + ");}",
                "}",
            ]
        )
        seeds = {"anchors": ["V.java:5-5 observe"], "stack": [], "lines": []}
        rec = Record([source_key])
        stats = worker.run({"V.java": text.encode()}, seeds, lambda f: True, rec)
        assert stats["logs"] == 1 and not stats["diagnostics"] and not stats["syntax"]
        census.reconcile(stats)
        (owner,) = rec.by_name[source_key.encode()]
        for item in project(rec, [dict(method=source_key, **rec.by_id[owner])]):
            p = item["paths"]
            d = {key: len(v) - 1 for key, v in p.items()}
            out.append(dict(control=name, mode=item["mode"], **d))
            assert (d["instance"] > 0) == (name == "instance"), out[-1]
            assert (d["static"] > 0) == (
                name in ("static", "shortcut", "cycle", "detour", "limit")
            ), out[-1]
            if name in ("shadow", "shadow_instance", "other_id", "outside"):
                assert d["shortest"] == -1
            if name == "shortcut":
                assert 0 < d["shortest"] < d["static"]
            if name == "cycle":
                assert d["static_simple"] == -1
            if name == "detour":
                assert d["static_simple"] > d["static"] > 0
            if name == "limit":
                assert d["static"] == 24, out[-1]
    return out


def input_roles(seed):
    return {
        name: int(name in seed["anchors"]) + 2 * int(name in seed["stack"])
        for name in seed["anchors"] + seed["stack"]
    }


def activated(inputs):
    # Whole.Key.contains matches the declaration start against the seed span.
    # All seed keys have unique, exact declarations in this particular corpus.
    def parse(name):
        path, tail = name.rsplit(":", 1)
        span, method = tail.split(" ", 1)
        lo, hi = map(int, span.split("-"))
        return path, lo, hi, method

    spans = {k: parse(k) for k in inputs}
    result = {}
    for k, (path, start, _, method) in spans.items():
        mask = 0
        for anchor, (source, lo, hi, label) in spans.items():
            if (
                path == source
                and lo <= start <= hi
                and (
                    label == method
                    or (method == "<init>" and label and label[0].isupper())
                )
            ):
                mask |= inputs[anchor]
        result[k] = mask
    return result


def check_roots(seed, roots, targets):
    inputs = input_roles(seed)
    roles = activated(inputs)
    assert len(roots) == len(inputs) and dict(roots) == roles
    for t in targets:
        assert roles.get(t["method"], 0) == t["role"]
        assert int(t["method"] not in inputs) == t["off_root"]


def evaluate(worker, job):
    rec = Record(job["labels"])
    files = orig.ninth_graph.sources(job["row"])
    stats = worker.run(files, job["seeds"], orig.ninth_graph.prod, rec)
    observed = rec.finish(job["case"], job["seeds"], files, stats, job["top"])
    s = observed["summary"]
    s["root_targets"] = sum(t["role"] > 0 for t in observed["targets"])
    s["off_root"] = sum(t["off_root"] for t in observed["targets"])
    assert all(str(v) == str(job["summary"][k]) for k, v in s.items()), s["issue"]
    assert observed["targets"] == job["targets"]
    check_roots(job["seeds"], rec.roots.values(), observed["targets"])
    return {
        "census": census.reconcile(stats),
        "summary": s,
        "targets": observed["targets"],
        "paths": project(rec, observed["targets"]),
        "roots": sorted(rec.roots.items()),
        "input_sha": job["input_sha"],
    }


@cache
def fingerprint(pilot=False):
    # Checkpoints predating the span check used exact roles only. Permit that
    # specific code pin with identical class bytes and recheck all active roles.
    chunks = []
    for path in [Path(__file__), Path(census.__file__)]:
        if pilot:
            f = (
                "5a2cbd891abd8c24e5ec823920b324a7edcaa188:research/graph-atlas/atlas/"
                + path.name
            )
            chunks.append(subprocess.check_output(["git", "show", f]))
        else:
            chunks.append(path.read_bytes())
    for path in [
        Path("whole/worker.py"),
        Path("whole/OriginalWitness.java"),
        classes / "keys.txt",
        *sorted(classes.glob("*.class")),
    ]:
        chunks.append(path.read_bytes())
    return sha(b"".join(hashlib.sha256(data).digest() for data in chunks))


def checkpoint(job, tag, worker=None):
    k = job["case"]["issue"]
    path = work / (k + ".json.gz")
    stamp = sha((job["stamp"] + tag).encode())
    if not path.exists():
        assert worker is not None, ("missing", k)
        d = evaluate(worker, job)
        data = json.dumps(d, sort_keys=True, separators=(",", ":"))
        tmp = path.with_suffix(".writing")
        tmp.write_bytes(
            gzip.compress(
                json.dumps([stamp, sha(data.encode()), data]).encode(), mtime=0
            )
        )
        tmp.replace(path)
    signed, checksum, data = json.loads(gzip.decompress(path.read_bytes()))
    if signed != stamp:
        assert signed == sha((job["stamp"] + fingerprint(pilot=True)).encode()), k
    assert sha(data.encode()) == checksum, k
    d = json.loads(data)
    assert d["targets"] == job["targets"] and d["input_sha"] == job["input_sha"]
    assert all(str(job["summary"][a]) == str(b) for a, b in d["summary"].items())
    assert len(d["paths"]) == len(job["targets"]) * 2
    roots = dict(d["roots"])
    assert len(roots) == len(d["roots"])
    check_roots(job["seeds"], roots.values(), d["targets"])
    return d


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive")
    parser.add_argument("scratch")
    parser.add_argument("stage", choices=["build", "run", "tables"])
    parser.add_argument("--group", choices=["all", "strict", "pilot"], default="all")
    parser.add_argument("--lane", choices=[1, 2, 3], type=int)
    parser.add_argument("--heap", type=int, default=5500)
    args = parser.parse_args()
    assert root != work and not work.is_relative_to(Path.cwd())
    jobs, labels = inputs()
    print("verified historical inputs", len(jobs), flush=True)
    if args.stage == "build":
        compile_observer(labels)
        worker = full.coverage.Worker(heap=768, cpus=1, extra=True)
        try:
            rows = controls(worker)
            orig.save(work / "controls.csv", rows)
            print("verified controls", len(rows), fingerprint())
        finally:
            worker.close()
        return
    tag = fingerprint()
    chosen = [
        k
        for k, j in jobs.items()
        if args.group == "all"
        or (args.group == "pilot" and k in pilot)
        or (args.group == "strict" and int(j["case"]["strict"]))
    ]
    if args.stage == "tables":
        from .original_witness_tables import tables

        tables(work, args.group, {k: checkpoint(jobs[k], tag) for k in chosen}, jobs)
        return
    batch = []
    for strict in (1, 0):
        group = sorted(
            (k for k in chosen if int(jobs[k]["case"]["strict"]) == strict),
            key=lambda k: -int(jobs[k]["summary"]["nodes"]),
        )
        weights = [int(jobs[k]["summary"]["nodes"]) ** 0.89 for k in group]
        total = sum(weights)
        load = 0
        for k, w in zip(group, weights):
            if args.lane is None or min(3, int(load * 3 / total) + 1) == args.lane:
                batch.append(k)
            load += w
    worker = full.coverage.Worker(heap=args.heap, cpus=1, extra=True)
    try:
        for i, k in enumerate(batch, 1):
            t = time.monotonic()
            d = checkpoint(jobs[k], tag, worker)
            print(
                i,
                len(batch),
                k,
                d["summary"]["strict"],
                d["summary"]["nodes"],
                len(d["targets"]),
                round(time.monotonic() - t, 2),
                flush=True,
            )
    finally:
        worker.close()


if __name__ == "__main__":
    main()
