"""Measure the 271 original reports on every Java file in each pre-fix tree."""

import csv
import hashlib
import json
import os
import sys
from collections import Counter
from pathlib import Path

from whole.worker import Worker, modes

from . import ninth_graph
from .data import root
from .report import by_key

deep = ("deep_values", "deep_receiver", "deep_bothcall")
metrics = (*modes, *deep)
fields = [
    "parsed",
    "methods",
    "boundMethods",
    "nodes",
    "edges",
    "methodEdges",
    "sourceInvocations",
    "siteSource",
    "siteOther",
    "siteUncertain",
    "unvisitedSites",
    "syntax",
    "diagnostics",
    "decl_static",
    "decl_instance",
    "decl_local",
    "decl_parameter",
    "boundAccess",
    "unboundAccess",
    "edge_argument",
    "edge_return",
    "edge_load",
    "edge_store",
    "logMethods",
    "frameMethods",
    "logs",
    "frameCalls",
    "exactFrameNodes",
]


def json_rows(name):
    with open(f"results/{name}.jsonl") as stream:
        return [json.loads(line) for line in stream]


def observations():
    rows = by_key("original-pairs")
    lines = json_rows("original-lines")
    assert [r["issue"] for r in lines] == list(rows)
    inputs = {r["issue"]: {"lines": r["lines"]} for r in lines}
    labels = {}
    for repo in ("flink", "zookeeper"):
        pins = by_key(repo)
        for r in json_rows(repo + "-links"):
            k = r["issue"]
            assert rows[k]["repo"] == repo and "anchors" not in inputs[k]
            assert all(pins[k][a] == rows[k][a] for a in ("parent", "fix", "gold"))
            inputs[k].update(anchors=r["anchors"][:6], stack=r["stack"][:10])
        for r in json_rows(repo):
            k = r["issue"]
            if k not in rows:
                continue
            assert k not in labels
            labels[k] = sorted(f"{p}:{lo}-{hi} {n}" for p, lo, hi, n in r["gold"])
            assert len(set(labels[k])) == len(labels[k]) == int(rows[k]["gold"])
            off = set(labels[k]).difference(inputs[k]["stack"], inputs[k]["anchors"])
            assert len(off) == int(rows[k]["off_root"])
    assert len(rows) == len(labels) == 271
    assert sum(map(len, labels.values())) == 972
    assert sum(int(r["off_root"]) for r in rows.values()) == 890
    assert sum(int(r["strict"]) for r in rows.values()) == 60
    return rows, inputs, labels


class Collect:
    def __init__(self, names):
        self.by_name = {k.encode(): [] for k in names}
        self.by_id = {}
        self.roles = bytearray([0])
        self.hist = {m: Counter() for m in metrics}
        self.extra = None

    def add(self, i, distances):
        if self.roles[i] == 0:
            for m, n in distances.items():
                if n > 0:
                    self.hist[m][n] += 1
        if i in self.by_id:
            self.by_id[i].update(distances)

    def __call__(self, line):
        if line.startswith(b"R\t"):
            f = line.rstrip(b"\n").split(b"\t")
            i = int(f[1])
            assert len(self.roles) == i
            self.roles.append(int(f[9]))
            if f[2] in self.by_name:
                self.by_name[f[2]].append(i)
                self.by_id[i] = {"expr": int(f[4]), "role": int(f[9])}
            self.add(i, dict(zip(modes, map(int, f[10::2]), strict=True)))
        elif line.startswith(b"Z\t"):
            _, idx, *v = line.decode().strip().split("\t")
            if idx == "0":
                assert self.extra is None
                self.extra = [v.index(m) for m in deep]
            else:
                self.add(int(idx), {m: int(v[j]) for m, j in zip(deep, self.extra)})

    def finish(self, case, seeds, files, stats, prior):
        assert self.extra and len(self.roles) == 1 + stats["methods"]
        assert stats["parsed"] == len(files)
        assert stats["sourceInvocations"] == sum(
            stats.get(k, 0)
            for k in ("siteSource", "siteOther", "siteUncertain", "unvisitedSites")
        )
        result = dict(case, digest=stats["digest"])
        result.update({k: stats.get(k, 0) for k in fields})
        result.update(anchors=len(seeds["anchors"]), stack=len(seeds["stack"]))
        result["pool"] = self.roles.count(0) - 1
        changed = []
        for raw, ids in self.by_name.items():
            name = raw.decode()
            item = self.by_id[ids[0]] if len(ids) == 1 else {}
            off = int(name not in seeds["anchors"] and name not in seeds["stack"])
            t = {
                "issue": case["issue"],
                "method": name,
                "off_root": off,
                "in_tree": int(name.rsplit(":", 1)[0] in files),
                "matches": len(ids),
                "expr": item.get("expr", 0),
                "role": item.get("role", -1),
                "prior": int(name in prior),
            }
            for m in metrics:
                t[m] = item.get(m, -1)
            for m in deep:
                assert t[m[5:]] == (t[m] if t[m] <= 24 else -1)
            changed.append(t)
        result["in_tree"] = sum(t["in_tree"] for t in changed)
        result["unique"] = sum(t["matches"] == 1 for t in changed)
        result["with_expr"] = sum(t["expr"] > 0 for t in changed)
        candidates = [t for t in changed if t["off_root"] and t["role"] == 0]
        result["off_mapped"] = len(candidates)
        result["prior_off"] = sum(t["prior"] for t in changed if t["off_root"])
        for m, hist in self.hist.items():
            hit = [t for t in candidates if t[m] > 0]
            best = min((t[m] for t in hit), default=-1)
            result[m + "_pool"] = sum(hist.values())
            result[m + "_targets"] = len(hit)
            result[m + "_prior"] = sum(t["prior"] for t in hit)
            result[m + "_best"] = best
            result[m + "_before"] = sum(n for d, n in hist.items() if d < best)
            result[m + "_through"] = result[m + "_before"] + hist[best]
            assert len(hit) <= result[m + "_pool"] <= result["pool"]
        return {"summary": result, "targets": changed}


def save(path, rows):
    tmp = path.with_suffix(".tmp")
    with tmp.open("w") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    tmp.replace(path)


def run():
    assert __debug__ and not os.getenv("WHOLE_PLACEBO")
    os.environ.update(GIT_NO_LAZY_FETCH="1", GIT_NO_REPLACE_OBJECTS="1")
    cases, inputs, labels = observations()
    prior = by_key("producer-study")
    ninth_graph.cache = root
    with open(sys.argv[2]) as f:
        census = list(csv.DictReader(f))
    assert [r["issue"] for r in census] == list(cases)
    dest = root / "original-checkpoints"
    dest.mkdir(exist_ok=True)
    classes = Path(os.getenv("WHOLE_CLASSES", Path(os.environ["RUN"]) / "classes"))
    assert (classes / "Whole.class").is_file()
    fingerprint = hashlib.sha256()
    for path in [
        Path(__file__),
        Path(ninth_graph.__file__),
        Path("whole/worker.py"),
        Path("whole/source.py"),
        *sorted(classes.glob("*.class")),
    ]:
        fingerprint.update(hashlib.sha256(path.read_bytes()).digest())
    worker = Worker(heap=int(os.getenv("ORIGINAL_HEAP", "5500")), cpus=1, extra=True)
    subset = set(sys.argv[3:])
    assert subset <= set(cases) | {"flink", "zookeeper"}
    completed = []
    try:
        for r in census:
            k = r["issue"]
            case = cases[k]
            assert r["repo"] == case["repo"] and r["parent"] == case["parent"]
            assert r["dataset"] == "original" and int(r["nonregular_java"]) == 0
            top = json.loads(prior[k]["producers_top"])
            stamp = fingerprint.copy()
            stamp.update(
                json.dumps(
                    [r, case, inputs[k], labels[k], top], sort_keys=True
                ).encode()
            )
            key = stamp.hexdigest()
            path = dest / (k + ".json")
            data = json.loads(path.read_bytes()) if path.exists() else {}
            if data.get("key") != key:
                if subset and k not in subset and r["repo"] not in subset:
                    continue
                files = ninth_graph.sources(r)
                collector = Collect(labels[k])
                stats = worker.run(files, inputs[k], ninth_graph.prod, collector)
                data = collector.finish(case, inputs[k], files, stats, top)
                del files, collector
                data["key"] = key
                tmp = path.with_suffix(".tmp")
                tmp.write_text(json.dumps(data))
                tmp.replace(path)
                print(k, stats["parsed"], stats["methods"], stats["nodes"], flush=True)
            assert data["summary"]["issue"] == k
            assert [v["method"] for v in data["targets"]] == labels[k]
            completed.append(data)
    finally:
        worker.close()
    assert completed and (subset or len(completed) == len(cases))
    prefix = "original" if len(completed) == len(cases) else "partial"
    save(dest / (prefix + "-cases.csv"), [d["summary"] for d in completed])
    save(dest / (prefix + "-targets.csv"), [t for d in completed for t in d["targets"]])
    print("verified", len(completed), "of", len(cases))


if __name__ == "__main__":
    run()
