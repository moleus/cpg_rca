"""Replay all Synapse sources jointly and by directory without changing the ranker."""

import csv
import gzip
import hashlib
import json
import os
import sys
from collections import Counter, defaultdict
from pathlib import Path

channels = ("expr", "values", "receiver", "bothcall")
fields = [
    "parsed",
    "methods",
    "boundMethods",
    "syntax",
    "diagnostics",
    "sourceInvocations",
    "siteSource",
    "siteOther",
    "siteUncertain",
    "unvisitedSites",
    "boundAccess",
    "unboundAccess",
    "nodes",
    "edges",
    "methodEdges",
    "decl_local",
    "decl_parameter",
    "decl_instance",
    "decl_static",
    "edge_argument",
    "edge_assign",
    "edge_load",
    "edge_store",
    "edge_use",
    "edge_return",
    "frameMethods",
    "frameCalls",
    "logMethods",
    "logs",
]


def partition(files):
    groups = defaultdict(dict)
    for name, blob in files.items():
        parts = name.split("/")
        key = "main"
        if parts[0] == "scratch":
            depth = 3 if parts[1] == "asankha" else 2
            key = "/".join(parts[: min(depth, len(parts) - 1)])
        groups[key][name] = blob
    assert sum(map(len, groups.values())) == len(files)
    assert {p: b for group in groups.values() for p, b in group.items()} == files
    return dict(sorted(groups.items()))


def digest(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True).encode()).hexdigest()


class Projection:
    def __init__(self):
        self.methods = defaultdict(list)
        self.files = {}
        self.parts = []
        self.totals = Counter()

    def write(self, line):
        if line.startswith(b"F\t"):
            _, path, methods, _, calls, _ = line.decode().rstrip("\n").split("\t")
            assert path not in self.files
            self.files[path] = (int(methods), int(calls))
        elif line.startswith(b"R\t"):
            row = line.decode().rstrip("\n").split("\t")[1:]
            distances = list(map(int, row[9::2]))
            assert len(distances) == 8
            self.methods[row[1]].append(
                tuple(
                    int(x > 0)
                    for x in (int(row[3]), distances[0], distances[1], distances[7])
                )
            )

    def add(self, name, files, stats):
        metrics = {k: stats.get(k, 0) for k in fields}
        assert metrics["parsed"] == len(files)
        assert (
            sum(
                metrics[k]
                for k in ("siteSource", "siteOther", "siteUncertain", "unvisitedSites")
            )
            == metrics["sourceInvocations"]
        )
        assert (
            sum(v for k, v in stats.items() if k.startswith("edge_"))
            == metrics["edges"]
        )
        self.parts.append(
            dict(
                group=name,
                paths=digest(sorted(files)),
                graph=stats["digest"],
                **metrics,
            )
        )
        self.totals.update(metrics)

    def verify(self, files):
        assert self.files.keys() == files.keys()
        counted = Counter()
        for key, items in self.methods.items():
            counted[key.rsplit(":", 1)[0]] += len(items)
        assert counted == Counter({p: v[0] for p, v in self.files.items()})
        assert self.totals["methods"] == counted.total()
        assert self.totals["sourceInvocations"] == sum(
            calls for _, calls in self.files.values()
        )


def compare(joined, split, targets):
    assert joined.files == split.files
    inventory = {key: len(rows) for key, rows in joined.methods.items()}
    assert inventory == {key: len(rows) for key, rows in split.methods.items()}
    result = {"inventory": digest(inventory)}
    for label, keys in [("all", set(inventory)), ("edit", targets)]:
        unique = {key for key in keys if inventory.get(key) == 1}
        result[label + "_keys"] = len(keys)
        result[label + "_unique"] = len(unique)
        for i, channel in enumerate(channels):
            before, after = [
                {key for key in unique if projection.methods[key][0][i]}
                for projection in (joined, split)
            ]
            for name, members in [
                ("kept", before & after),
                ("lost", before - after),
                ("gained", after - before),
                ("neither", unique - before - after),
            ]:
                result[f"{label}_{channel}_{name}"] = len(members)
    return result


def save(path, rows):
    tmp = path.with_suffix(".writing")
    with tmp.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    tmp.replace(path)


def run():
    from .ninth_graph import (
        Worker,
        by_key,
        dest,
        observations,
        prod,
        production_for,
        sources,
        wave,
    )

    _, _, variant, folder = sys.argv
    if not __debug__ or os.getenv("WHOLE_PLACEBO") == "1":
        raise RuntimeError("Enable assertions and unset WHOLE_PLACEBO")
    assert variant in {"legacy", "coverage"} and wave == "eleventh"
    classes = Path(os.environ["WHOLE_CLASSES"])
    assert (classes / "Whole.class").exists()
    assert (b"Coverage" in (classes / "Whole.class").read_bytes()) == (
        variant == "coverage"
    )
    compiler = digest(
        {
            p.name: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in classes.glob("*.class")
        }
    )
    cases = {
        k: r for k, r in by_key("eleventh-census").items() if r["repo"] == "synapse"
    }
    assert len(cases) == 32
    with open("whole/results/eleventh/graphs.csv") as f:
        previous = {r["issue"]: r for r in csv.DictReader(f) if r["view"] == "all"}
    with open("whole/results/eleventh/all-audit.csv") as f:
        audit = {r["issue"]: r for r in csv.DictReader(f)}
    output = Path(folder)
    output.mkdir(parents=True, exist_ok=True)
    rows, parts = [], []
    worker = Worker(heap=3072, cpus=1, extra=True, log_info=False)
    try:
        for key, case in sorted(cases.items()):
            files = sources(case)
            seeds = observations(key, "all")
            ref = previous[key]
            assert digest(seeds) == ref["roots_sha256"]
            assert ref["manifest"] == case["java_manifest_sha256"]
            assert ref["digest"] == audit[key]["digest"]
            joined, split = Projection(), Projection()
            for view, graph, groups in [
                ("joined", joined, {"whole": files}),
                ("split", split, partition(files)),
            ]:
                for name, group in groups.items():
                    stats = worker.run(
                        group, seeds, production_for(wave, prod), graph.write
                    )
                    graph.add(name, group, stats)
                graph.verify(files)
                parts.extend(dict(issue=key, view=view, **p) for p in graph.parts)
            assert joined.totals["sourceInvocations"] == int(ref["sourceInvocations"])
            if variant == "legacy":
                assert joined.parts[0]["graph"] == ref["digest"]
                for field in fields:
                    assert joined.totals[field] == int(ref[field] or 0), (key, field)
            with gzip.open(dest / "prior" / (key + "-targets.tsv.gz"), "rt") as f:
                labels = list(csv.DictReader(f, delimiter="\t"))
            assert all(row["issue"] == key for row in labels)
            targets = {row["method"] for row in labels}
            assert len(labels) == len(targets) == int(audit[key]["gold"])
            delta = compare(joined, split, targets)
            if variant == "legacy":
                assert delta["edit_unique"] == int(audit[key]["declared_targets"])
                for c in channels:
                    assert delta[f"edit_{c}_kept"] + delta[f"edit_{c}_lost"] == int(
                        audit[key]["target_expr" if c == "expr" else c + "_targets"]
                    )
            rows.append(
                dict(
                    issue=key,
                    primary=audit[key]["primary"],
                    compiler=compiler,
                    manifest=ref["manifest"],
                    roots=ref["roots_sha256"],
                    groups=len(split.parts),
                    **delta,
                )
            )
            print(
                key,
                len(files),
                joined.totals["unvisitedSites"],
                split.totals["unvisitedSites"],
                flush=True,
            )
    finally:
        worker.close()
    assert sum(int(row["primary"]) for row in rows) == 5
    save(output / (variant + "-graphs.csv"), parts)
    save(output / (variant + "-changes.csv"), rows)


if __name__ == "__main__":
    run()
