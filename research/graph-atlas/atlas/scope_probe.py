"""Check source identity and invocation losses on historical Synapse and JDO parents."""

import io
import json
import os
import subprocess
import sys
import tempfile
from collections import Counter, defaultdict
from pathlib import Path

from atlas.ninth_graph import observations, prod, production_for, sources, wave
from atlas.order_probe import Capture, compile_probe, source
from atlas.report import by_key
from whole.routes_extract import RESULTS, load, read, sha, write
from whole.worker import Worker

DEST = RESULTS / ("synapse-scope" if wave == "eleventh" else "jdo-scope")
METRICS = [
    "parsed",
    "methods",
    "boundMethods",
    "nodes",
    "edges",
    "methodEdges",
    "syntax",
    "diagnostics",
    "sourceInvocations",
    "siteSource",
    "siteOther",
    "siteUncertain",
    "unvisitedSites",
    "boundAccess",
    "unboundAccess",
    "decl_local",
    "decl_parameter",
    "decl_instance",
    "decl_static",
    "logs",
    "frameCalls",
    "fromInitializer",
    "fromOuter",
    "fromLhs",
    "rescuedInMethod",
    "recoveredSource",
    "recoveredOther",
    "recoveredUncertain",
    "stillAttached",
    "detached",
]
MODES = ("values", "receiver", "bothcall", "deep_values", "deep_receiver", "deep_bothcall")


def scope(path):
    parts = path.split("/")
    if wave == "thirteenth" and parts[0].endswith(("11", "20")):
        return "version" + parts[0][-2:]
    if parts[0] != "scratch":
        return "main"
    return "/".join(parts[: 3 if parts[1] == "asankha" else 2])


def partition(files):
    groups = defaultdict(dict)
    for path, data in files.items():
        groups[scope(path)][path] = data
    assert {k: v for group in groups.values() for k, v in group.items()} == files
    return dict(sorted(groups.items()))


def digest(records):
    return sha(json.dumps(records, sort_keys=True, separators=(",", ":")).encode())


def manifest(files):
    return digest([(k, len(v), sha(v)) for k, v in sorted(files.items())])


def inventory(data):
    methods = []
    features = []
    extra = {}
    seen = set()
    cols = None
    for line in io.BytesIO(data):
        if line.startswith(b"F\t"):
            _, name, defs, _, calls, _ = line.decode().rstrip("\n").split("\t")
            assert name not in seen
            seen.add(name)
            yield "file", name, (int(defs), int(calls))
        if line.startswith(b"R\t"):
            row = line.decode().rstrip("\n").split("\t")
            assert int(row[1]) == len(methods) + 1 and len(row) == 26
            methods.append(row[2])
            features.append(tuple(map(int, (row[9], row[10], row[12], row[24]))))
        if line.startswith(b"Z\t"):
            _, key, *row = line.decode().rstrip("\n").split("\t")
            if key == "0":
                assert cols is None
                cols = [row.index(m) for m in MODES[3:]]
            else:
                i = int(key)
                assert i not in extra and 1 <= i <= len(methods)
                extra[i] = tuple(int(row[c]) for c in cols)
    assert cols is not None
    occurrences = Counter()
    for i, method in enumerate(methods, 1):
        occurrences[method] += 1
        values = features[i - 1] + extra.get(i, (-1, -1, -1))
        assert all((d if d <= 24 else -1) == b for b, d in zip(values[1:4], values[4:], strict=True))
        yield "method", (method, occurrences[method]), values


class Trace(Capture):
    def __init__(self):
        super().__init__()
        self.raw = io.BytesIO()

    def record(self, raw):
        if raw.startswith((b"R\t", b"F\t", b"Z\t")):
            self.raw.write(raw)
        else:
            super().record(raw)

    def visit(self, worker, files, seeds):
        from atlas.variable_census import reconcile

        self.stats = worker.run(files, seeds, production_for(wave, prod), self.record)
        self.variables = reconcile(self.stats)
        self.files, self.methods = unpack(self.raw.getvalue())
        self.raw.close()
        assert self.files.keys() == files.keys()
        s = self.stats
        assert self.unbound.total() == s["methods"] - s["boundMethods"]
        assert len(self.rescued()) == sum(s.get(k, 0) for k in ("fromInitializer", "fromOuter", "fromLhs"))
        assert len(self.calls) + s.get("unvisitedSites", 0) == s["sourceInvocations"]
        check = Counter(
            "siteSource" if source(v) else "siteOther" if v == "other" else "siteUncertain"
            for _, v in self.calls.values()
        )
        for field in ("siteSource", "siteOther", "siteUncertain"):
            assert check[field] == s.get(field, 0)
        return self


def unpack(raw):
    files, methods = {}, {}
    for kind, k, v in inventory(raw):
        dest = files if kind == "file" else methods
        assert k not in dest
        dest[k] = v
    assert len(methods) == sum(v[0] for v in files.values())
    return files, methods


def collect(key, name, files, trace):
    return {
        "issue": key,
        "scope": name,
        "manifest": manifest(files),
        "graph": trace.stats["digest"],
        "overlaps": len(trace.types),
        "duplicate_errors": trace.duplicate_errors,
        "sites": digest(sorted(trace.calls.items())),
        "bindings": digest(sorted(trace.unbound.items())),
        "roles": digest(sorted((k, v[0]) for k, v in trace.methods.items())),
        **{field: trace.stats.get(field, 0) for field in METRICS},
        **trace.variables,
    }


def merge(parts, name):
    out = {}
    for part in parts:
        current = getattr(part, name)
        assert not out.keys() & current.keys()
        out.update(current)
    return out


def site_state(record):
    if record is None:
        return "absent"
    return "source" if source(record[1]) else record[1]


def changes(key, whole, parts, old):
    joined = merge(parts, "methods")
    assert merge(parts, "files") == whole.files
    assert joined.keys() == old.keys() == whole.methods.keys()
    assert all(v[0] == old[k][0] == whole.methods[k][0] for k, v in joined.items())
    combined = merge(parts, "calls")
    mask = whole.calls.keys() | combined.keys()
    slots = Counter(k[0] for k in mask)
    assert slots.keys() <= whole.files.keys()
    counts = Counter()
    for path, (_, size) in whole.files.items():
        assert slots[path] <= size
        if size > slots[path]:
            counts[scope(path), "absent", "absent", "absent", "na"] += size - slots[path]
    for k in mask:
        a, b = whole.calls.get(k), combined.get(k)
        left, right = site_state(a), site_state(b)
        start = left if wave == "thirteenth" or (a and a[0] == "normal") else "absent"
        change = "na"
        if left == right == "source":
            change = "same" if a[1] == b[1] else "different"
        counts[scope(k[0]), start, left, right, change] += 1
    assert counts.total() == whole.stats["sourceInvocations"]
    sites = [
        {"issue": key, "scope": g, "original": t, "overlay": a, "separate": b, "binding": c, "n": n}
        for (g, t, a, b, c), n in sorted(counts.items())
    ]
    later = sum((p.unbound for p in parts), Counter())
    gained = whole.unbound - later
    lost = later - whole.unbound
    assert (
        gained.total() - lost.total()
        == sum(p.stats["boundMethods"] for p in parts) - whole.stats["boundMethods"]
    )
    base = {
        "issue": key,
        "files": len(whole.files),
        "declarations": len(old),
        "parts": len(parts),
        "sources": whole.stats["sourceInvocations"],
        "overlaps": len(whole.types),
        "remaining": sum(len(p.types) for p in parts),
        "gained": gained.total(),
        "lost": lost.total(),
        "main_gain": sum(n for k, n in gained.items() if scope(k[0]) == "main"),
        "main_loss": sum(n for k, n in lost.items() if scope(k[0]) == "main"),
    }
    for i, mode in enumerate(MODES, 1):
        a = {k for k, v in old.items() if v[i] > 0}
        b = {k for k, v in whole.methods.items() if v[i] > 0}
        c = {k for k, v in joined.items() if v[i] > 0}
        base.update(
            {
                mode + "_" + n: len(group)
                for n, group in [
                    ("original", a),
                    ("overlay", b),
                    ("separate", c),
                    ("union", a | b | c),
                    ("new", c - (a | b)),
                    ("dropped", b - c),
                ]
            }
        )
    return base, sites, joined


def paired(key, files, roots, worker, old, historical, inventory_files):
    whole = Trace().visit(worker, files, roots)
    assert whole.files == inventory_files
    rows = [collect(key, "together", files, whole)]
    parts = []
    for group, subset in partition(files).items():
        trace = Trace().visit(worker, subset, roots)
        rows.append(collect(key, group, subset, trace))
        parts.append(trace)
    base, sites, combined = changes(key, whole, parts, old)
    assert rows[0]["varSyntax"] == sum(row["varSyntax"] for row in rows[1:])
    if wave == "thirteenth":
        assert whole.stats["digest"] == historical["digest"] and old == whole.methods
    for field in ("parsed", "methods", "boundMethods", "sourceInvocations", "syntax", "diagnostics"):
        assert int(historical[field]) == rows[0][field], (key, field)
    for cls, field in zip(
        ("absent", "source", "other", "unknown"),
        ("unvisitedSites", "siteSource", "siteOther", "siteUncertain"),
        strict=True,
    ):
        assert sum(r["n"] for r in sites if r["original"] == cls) == int(historical[field]), (key, cls)
    base["original_digest"] = historical["digest"]
    base["roots"] = historical["roots_sha256"]
    return rows, base, sites, whole.methods, combined


def fixture(worker, duplicate):
    files = {
        "java/p/A.java": b"package p; class A {int v=f(); int f(){return 1;} }",
        "scratch/asankha/one/p/A.java": (b"package p;" if duplicate else b"package q;")
        + b" class A {int v=f(); int f(){return 2;} }",
    }
    whole = Trace().visit(worker, files, {})
    parts = [Trace().visit(worker, subset, {}) for subset in partition(files).values()]
    summary, sites, _ = changes("fixture", whole, parts, whole.methods)
    assert summary["overlaps"] == int(duplicate) and summary["remaining"] == 0
    assert summary["gained"] == int(duplicate) and not summary["lost"]
    assert summary["sources"] == 2 and all(r["separate"] == "source" for r in sites)
    if not duplicate:
        assert all(r["binding"] == "same" for r in sites)


def compare_edits(outputs):
    edits = []
    counts = Counter()
    groups = by_key("strict-depth")
    for e in read(Path("results/consistent-targets.csv")):
        k = e["issue"]
        if k not in outputs:
            continue
        old, one, many = outputs[k]
        i = int(e["id"])
        name = list(old)[i - 1]
        assert name[1] == 1 and (name[0], 2) not in old
        assert old[name][5] == int(e["original"]) and all(d[name][0] == 0 for d in (old, one, many))
        counts[k] += 1
        entry = {"issue": k, "id": i, "scope": scope(name[0].rsplit(":", 1)[0]), "group": groups[k]["group"]}
        for version, graph in zip(("original", "overlay", "separate"), (old, one, many), strict=True):
            for m, distance in zip(MODES, graph[name][1:], strict=True):
                entry[version + "_" + m] = distance
        edits.append(entry)
    assert counts == {k: int(groups[k]["gold"]) for k in outputs}
    return edits


def run(lab, worker):
    fixture(worker, False)
    fixture(worker, True)
    if lab == "fixtures":
        return
    cases = by_key(wave + "-census")
    groups = by_key("strict-depth")
    keys = {k for k, r in groups.items() if r["repo"] == "synapse"} if wave == "eleventh" else {"JDO-246"}
    assert len(keys) == (5 if wave == "eleventh" else 1) and all(groups[k]["wave"] == wave for k in keys)
    rows, summaries, transitions, outputs = [], [], [], {}
    for g, raw in load(Path(lab), None, wave, keys.copy()):
        k = g["issue"]
        keys.remove(k)
        assert g["parent"] == cases[k]["parent"] and g["manifest"] == cases[k]["java_manifest_sha256"]
        files = sources(cases[k])
        roots = observations(k, "all")
        assert sha(json.dumps(roots, sort_keys=True).encode()) == g["roots_sha256"]
        inventory_files, old = unpack(raw)
        assert inventory_files.keys() == files.keys() and raw.endswith(b"D\t" + g["digest"].encode() + b"\n")
        rec, base, sites, one, many = paired(k, files, roots, worker, old, g, inventory_files)
        rows.extend(rec)
        summaries.append(base)
        transitions.extend(sites)
        outputs[k] = (old, one, many)
        print(k, base["gained"], base["lost"], flush=True)
    assert not keys
    write(DEST / "graphs.csv", rows)
    write(DEST / "coverage.csv", summaries)
    write(DEST / "sites.csv", transitions)
    write(DEST / "edits.csv", compare_edits(outputs))


def compile_scopes(classes):
    compile_probe(classes)
    var = classes / "VariableCoverage.java"
    observer = classes / "OrderProbe.java"
    v = Path("whole/VariableCoverage.java").read_text()
    o = Path("whole/OrderProbe.java").read_text()
    assert v.count("final class VariableCoverage") == o.count("extends Coverage") == 1
    var.write_text(v.replace("final class VariableCoverage", "class VariableCoverage"))
    observer.write_text(o.replace("extends Coverage", "extends VariableCoverage"))
    subprocess.run(["java", "-m", "jdk.compiler/com.sun.tools.javac.Main", "-proc:none",
                    "-cp", classes, "-d", classes, var, "whole/LoopLinks.java", observer], check=True)


def main(lab, scratch):
    assert __debug__ and wave in ("eleventh", "thirteenth")
    os.environ.update(ATLAS_ORDER_ALL="1", GIT_NO_LAZY_FETCH="1", GIT_NO_REPLACE_OBJECTS="1")
    os.environ.pop("WHOLE_SWAP", None)
    os.environ.pop("WHOLE_PLACEBO", None)
    with tempfile.TemporaryDirectory(dir=scratch) as root:
        compile_scopes(Path(root))
        os.environ["WHOLE_CLASSES"] = root
        worker = Worker(heap=3072, cpus=1, extra=True, log_info=wave == "thirteenth")
        try:
            run(lab, worker)
        except BaseException:
            if worker.proc and worker.proc.poll() is None:
                worker.proc.kill()
                worker.proc.wait()
            raise
        finally:
            worker.close()


if __name__ == "__main__":
    main(*sys.argv[2:])
