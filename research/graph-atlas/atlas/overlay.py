"""Separate full-source experiment. Keep the primary graph and ranking intact."""

import gzip
import hashlib
import json
import os
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path("whole").resolve()))
from probes import CHECKS, inspect
from score import save, zipped
from verify import read, tsv
from worker import Worker, work

published = Path("whole/results")
dest = work / "overlay"
columns = ("base", "cell", "handler", "dispatch", "union")
additional = [
    ("cell_other_index", "", "int[] a={7,7};a[0]=origin();error(a[1]);", False),
    ("cell_other_array", "", "int[] a={7},b={7};a[0]=origin();error(b[0]);", False),
    ("cell_unknown_index", "", "int i=0;int[] a={7};a[i]=origin();error(a[0]);", True),
    ("cell_reset", "", "int[] a={7};a[0]=origin();a[0]=2;error(a[0]);", False),
    ("cell_read_first", "", "int[] a={7};error(a[0]);a[0]=origin();", False),
    (
        "wrong_handler",
        "static void fail(int n){if(n==1)throw new IllegalArgumentException();}",
        "try{fail(origin());}catch(IllegalStateException ex){error(1);return;}catch(IllegalArgumentException ex){}error(0);",
        False,
    ),
    (
        "dispatch_other_impl",
        "interface I{int fetch();} static class Impl implements I{public int fetch(){return origin();}} static class Other implements I{public int fetch(){return 7;}}",
        "I i=new Other();error(i.fetch());",
        False,
    ),
    (
        "dispatch_overload",
        "interface I{int fetch(int a);} static class Impl implements I{public int fetch(int a){return 6;} public int fetch(String a){return origin();}}",
        "I i=new Impl();error(i.fetch(2));",
        False,
    ),
]


def build(carriers=False):
    dest.mkdir(exist_ok=True, parents=True)
    # Independent class directories allow ninth and tenth to run concurrently.
    classes = (work / "carriers" / os.environ.get("ATLAS_INTAKE","ninth") / "classes"
               if carriers else dest / "classes")
    classes.mkdir(exist_ok=True,parents=True)
    visitor = Path("runtime/VariableGraph.java").read_bytes()
    assert (
        hashlib.sha256(visitor).hexdigest()
        == "49208328e399fdbd49e37b225489c2581c9f2fdacc0b7fbc46658f435958e24e"
    )
    variable = classes / "VariableGraph.java"
    variable.write_bytes(
        visitor.replace(
            b"public final class VariableGraph", b"public class VariableGraph"
        )
    )
    base = Path("whole/Whole.java").read_text()
    for before, after in [
        ("public final class Whole", "public class Whole"),
        (
            "new Whole(Trees.instance(task),seeds,out,dump)",
            "new Carriers(task,seeds,out,dump)"
            if carriers
            else "new Overlay(task,seeds,out,dump)",
        ),
    ]:
        assert base.count(before) == 1
        base = base.replace(before, after)
    source = classes / "Whole.java"
    source.write_text(base)
    overlay = Path("runtime/Overlay.java")
    if carriers:
        body = overlay.read_text()
        assert body.count("final class Overlay") == 1
        overlay = classes / "Overlay.java"
        overlay.write_text(body.replace("final class Overlay", "class Overlay"))
    subprocess.run(
        [
            "java",
            "-XX:ActiveProcessorCount=1",
            "-m",
            "jdk.compiler/com.sun.tools.javac.Main",
            "-proc:none",
            "-d",
            classes,
            variable,
            source,
            overlay,
            *(["runtime/Carriers.java"] if carriers else []),
            "whole/Detail.java",
            "whole/Extra.java",
            "whole/Placebo.java",
        ],
        check=True,
    )
    os.environ["WHOLE_CLASSES"] = str(classes.resolve())


class Capture(Worker):
    def run(self, files, seeds, prod, write, dump=False):
        self.rows = []

        def accept(line):
            if line.startswith((b"V\t", b"R\t", b"L\t", b"DIST\t", b"EARLY\t", b"LINK\t")):
                self.rows.append(line.decode().rstrip("\n").split("\t"))
            write(line)

        return super().run(files, seeds, prod, accept, dump)


def probes():
    control = {r["probe"]: r for r in read(published / "probes.csv")}
    assert len(control) == len(CHECKS)
    worker = Capture(heap=768, cpus=1, detail=True)
    checks = []
    try:
        for case in CHECKS + additional:
            r = inspect(worker, *case)
            k = r["probe"]
            if k in control:
                assert all(str(v) == control[k][name] for name, v in r.items()), k
            (origin,) = [
                a[1] for a in worker.rows if a[0] == "R" and a[2].endswith(" origin")
            ]
            table = {a[1]: a[2:] for a in worker.rows if a[0] == "V"}
            assert tuple(table["0"]) == columns
            values = list(map(int, table.get(origin, [-1] * len(columns))))
            assert (values[0] if values[0] <= 24 else -1) == r["receiver"]
            checks.append(r | dict(zip(columns, values, strict=True)))
    finally:
        worker.close()
    by_key = {r["probe"]: r for r in checks}
    for k, op in (
        ("array_store", "cell"),
        ("indirect_exception", "handler"),
        ("dispatch", "dispatch"),
    ):
        x = by_key[k]
        assert x["base"] < 0 and x[op] > 0 and x["union"] > 0 and x["changed"], k
    for k in (
        "cell_other_index",
        "cell_other_array",
        "wrong_handler",
        "dispatch_overload",
    ):
        assert not by_key[k]["changed"] and by_key[k]["union"] < 0, k
    assert by_key["cell_unknown_index"]["union"] > 0
    save(dest / "probes.csv", checks)
    for r in checks:
        print(r["probe"], r["changed"], r["base"], r["union"], flush=True)


def evaluate():
    builds = {
        r["issue"]: r for r in read(published / "new-build.csv") if r["scope"] == "all"
    }
    checked = {
        r["issue"]: r
        for r in read(published / "new-extra-ranks.csv")
        if r["model"] == "deep_receiver"
    }
    truth, prior, reference = defaultdict(set), defaultdict(dict), defaultdict(dict)
    for r in tsv(published / "new-targets.tsv.gz"):
        truth[r["issue"]].add(r["method"])
    for r in tsv(published / "new-features.tsv.gz"):
        if r["scope"] == "all":
            prior[r["issue"]][r["method"]] = float(r["initialized"])
    for r in tsv(published / "new-extra.tsv.gz"):
        if int(r["deep_receiver"]) > 0:
            reference[r["issue"]][int(r["id"])] = int(r["deep_receiver"])
    assert (
        len(builds) == 28
        and truth.keys() == prior.keys() == checked.keys() == builds.keys()
    )
    results = []
    with zipped(dest / "distances.tsv.gz") as out:
        out.writerow(["issue", "id", *columns])
        for k, r in builds.items():
            meta = json.loads((dest / (k + ".all.json")).read_bytes())
            assert all(
                str(meta[a]) == r[a]
                for a in (
                    "issue",
                    "parent",
                    "digest",
                    "methods",
                    "nodes",
                    "edges",
                    "parsed",
                    "input_manifest",
                )
            )
            method, distance = {}, {}
            with gzip.open(dest / (k + ".all.tsv.gz"), "rt") as f:
                for line in f:
                    if line.startswith("V\t"):
                        _, i, *values = line.rstrip("\n").split("\t")
                        if i == "0":
                            assert tuple(values) == columns
                            continue
                        assert int(i) not in distance
                        d = tuple(map(int, values))
                        assert (
                            len(d) == len(columns)
                            and d[-1] > 0
                            and all(x == -1 or x >= d[-1] for x in d)
                        )
                        distance[int(i)] = d
                        out.writerow([k, i, *d])
                    elif line.startswith("R\t"):
                        _, i, m, _ = line.split("\t", 3)
                        assert int(i) == len(method) + 1
                        method[int(i)] = m
                    elif line.startswith("D\t"):
                        assert line.strip().split("\t")[1] == meta["digest"]
            assert len(method) == meta["methods"] and distance.keys() <= method.keys()
            assert {i: d[0] for i, d in distance.items() if d[0] > 0} == reference[k]
            counts = Counter(method.values())
            assert all(counts[m] == 1 for m in truth[k])
            expanded = list(method.values()) + sorted(prior[k].keys() - counts.keys())
            for j, name in enumerate(columns):
                reach = {
                    method[i]: d[j]
                    for i, d in distance.items()
                    if d[j] > 0 and counts[method[i]] == 1
                }
                targets = truth[k] & reach.keys()

                def score(m, base=prior[k], dist=reach):
                    return base.get(m, 0.0) + (
                        0.32 / (3 + dist[m]) if m in dist else 0.0
                    )

                best = max(score(m) for m in truth[k])
                old_best = max(
                    (score(m) for m in truth[k] if m in prior[k]), default=None
                )
                v = dict(
                    issue=k,
                    repo=r["repo"],
                    mode=name,
                    methods=len(method),
                    pool=len(expanded),
                    reached=len(reach),
                    eligible=len(prior[k].keys() & reach.keys()),
                    targets=len(targets),
                    eligible_targets=len(targets & prior[k].keys()),
                    closest=min((reach[m] for m in targets), default=0),
                    candidate_rank=sum(score(m) >= old_best for m in prior[k])
                    if old_best is not None
                    else 0,
                    rank=sum(score(m) >= best for m in expanded),
                    **{
                        a: meta.get("overlay_" + a, 0)
                        for a in (
                            "cell",
                            "catchValue",
                            "catchControl",
                            "overrideResult",
                            "overrideArgument",
                        )
                    },
                )
                if j == 0:
                    for field, alias in (
                        ("reached", "reachable"),
                        ("eligible", "pool"),
                        ("targets", "targets"),
                        ("candidate_rank", "rank"),
                        ("eligible_targets", "eligible"),
                        ("closest", "closest"),
                    ):
                        assert v[field] == int(checked[k][alias]), (
                            k,
                            field,
                            v[field],
                            checked[k][alias],
                        )
                results.append(v)
    save(dest / "ranks.csv", results)
    for mode in columns:
        a = [r for r in results if r["mode"] == mode]
        print(
            mode,
            len(a),
            sum(r["targets"] > 0 for r in a),
            sum(0 < r["rank"] <= 10 for r in a),
        )


def main():
    if not __debug__ or os.getenv("WHOLE_PLACEBO") == "1":
        raise RuntimeError("Enable assertions and unset WHOLE_PLACEBO")
    if sys.argv[1] == "score":
        evaluate()
        return
    build()
    if sys.argv[1] == "probes":
        probes()
    elif sys.argv[1] == "graphs":
        subprocess.run(
            [
                sys.executable,
                "-B",
                "run.py",
                "--scopes",
                "all",
                "--cpus",
                "1",
                "--out",
                "overlay",
                *sys.argv[2:],
            ],
            cwd="whole",
            check=True,
        )
    else:
        raise ValueError(sys.argv[1])


if __name__ == "__main__":
    main()
