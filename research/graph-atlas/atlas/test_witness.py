"""Independent ranking experiment using resolved calls made by tests in the parent."""

import csv
import os
import subprocess
from collections import defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory

from .witness import documents, proposals, ranks, signals, words


def compile_observer(classes):
    visitor = Path("runtime/VariableGraph.java").read_text()
    assert visitor.count("public final class VariableGraph") == 1
    variable = classes / "VariableGraph.java"
    variable.write_text(
        visitor.replace(
            "public final class VariableGraph", "public class VariableGraph"
        )
    )
    body = Path("whole/Whole.java").read_text()
    token = "if (dump) outStream.println(line);"
    assert body.count(token) == 1
    source = classes / "Whole.java"
    source.write_text(
        body.replace(
            token, 'if (dump || line.startsWith("C\\t")) outStream.println(line);'
        )
    )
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
            "whole/Detail.java",
            "whole/Extra.java",
            "whole/Placebo.java",
        ],
        check=True,
    )


def inventory(worker, files, roots, prod, reference):
    methods, calls, receivers = {}, defaultdict(set), {}
    sites = 0

    def accept(line):
        nonlocal sites
        if line.startswith(b"C\t"):
            _, caller, target, _ = line.split(b"\t")
            calls[int(caller)].add(int(target))
            sites += 1
        elif line.startswith(b"R\t"):
            _, node, name, *cols = line.decode().rstrip("\n").split("\t")
            methods[int(node)] = name
            receivers[int(node)] = int(cols[9])

    stats = worker.run(files, roots, prod, accept)
    assert stats["digest"] == reference["digest"]
    assert stats["parsed"] == len(files) == int(reference["parsed"])
    assert sites == stats["methodEdges"] and len(methods) == int(
        reference["declarations"]
    )
    assert calls.keys() <= methods.keys() and all(
        v <= methods.keys() for v in calls.values()
    )
    return methods, calls, receivers, sites


def run(worker, k, case, ref, description, census):
    from .fresh import build
    from .ninth_graph import observations, prod, sources
    from .ninth_score import read_inputs

    query = words("\n".join(build.lines(description)))
    files = sources(census)
    methods, calls, distances, sites = inventory(
        worker, files, observations(k, "prior"), prod, ref
    )
    docs = documents(files, methods, prod)
    paths, test, production = docs
    evidence = signals(query, docs, calls)
    selections = {tag: proposals(branch) for tag, branch in evidence.items()}
    prior, gold = read_inputs(k, case)
    n = len(methods)
    for i, name in enumerate(sorted(prior.keys() - set(methods.values())), n + 1):
        methods[i] = name
    base = {i: prior.get(name, 0.0) for i, name in methods.items()}
    targets = {i for i, name in methods.items() if name in gold}
    assert len(base) == int(ref["pool"]) and len(targets) == int(ref["mapped"])
    distance = {
        i: value + (0.32 / (3 + distances[i]) if distances.get(i, -1) > 0 else 0)
        for i, value in base.items()
    }
    for name, scores in [("initialized", base), ("distance", distance)]:
        assert ranks(scores, targets) == int(ref[name]), (k, name)
    row = {
        name: ref[name]
        for name in (
            "issue",
            "repo",
            "primary",
            "unique",
            "outside",
            "digest",
            "parsed",
            "pool",
            "mapped",
            "initialized",
            "distance",
        )
    }
    row.update(
        test_methods=len(test),
        test_files=len(set(paths.values())),
        source_calls=sites,
        test_calls=sum(len(calls[i] & production.keys()) for i in test),
        query_terms=len(query),
        production_spans=len(production),
    )
    ledger = []
    for tag, selected in selections.items():
        row[tag + "_reachable"] = len(evidence[tag])
        row[tag + "_count"] = len(selected)
        row[tag + "_targets"] = len(selected.keys() & targets)
        priority = {
            i: (i in selected, selected.get(i, (0.0,))[0], value)
            for i, value in base.items()
        }
        row[tag + "_first"] = ranks(priority, targets)
        row[tag + "_cap"] = int(
            0 < int(ref["initialized"]) <= 10 or bool(selected.keys() & targets)
        )
        for label, score in (("", base), ("_distance", distance)):
            updated = score.copy()
            for i, (strength, _) in selected.items():
                updated[i] += 0.2 * strength
            row[tag + label] = ranks(updated, targets)
        for i, (strength, source) in selected.items():
            ledger.append(
                {
                    "issue": k,
                    "mode": tag,
                    "source": methods[source],
                    "method": methods[i],
                    "strength": format(strength, ".17g"),
                    "target": int(i in targets),
                }
            )
    return row, ledger


def main():
    from .ninth import descriptions, dest, expected, wave, write_csv
    from .ninth_graph import Worker, by_key

    def table(name):
        with (dest / (name + ".csv")).open() as f:
            rows = list(csv.DictReader(f))
        unique = {r["issue"]: r for r in rows}
        assert len(rows) == len(unique) == expected
        return unique

    cases, reference = table("eligibility"), table("prior-audit")
    descriptions_by_key = descriptions()
    manifests = by_key(wave + "-census")
    assert (
        cases.keys()
        == reference.keys()
        == descriptions_by_key.keys()
        == manifests.keys()
    )
    todo = sorted(k for k, r in cases.items() if int(r["primary"]))
    assert todo == sorted(k for k, r in reference.items() if int(r["primary"]))
    results, links = [], []
    with TemporaryDirectory(dir=dest) as scratch:
        compile_observer(Path(scratch))
        os.environ["WHOLE_CLASSES"] = scratch
        worker = Worker(heap=3072, cpus=1, extra=True)
        try:
            for k in todo:
                row, ledger = run(
                    worker,
                    k,
                    cases[k],
                    reference[k],
                    descriptions_by_key[k],
                    manifests[k],
                )
                results.append(row)
                links.extend(ledger)
                print(k, len(results), len(todo), flush=True)
        finally:
            worker.close()
    assert len(results) == len(todo) > 0
    write_csv(dest / "witness.csv", results)
    if links:
        write_csv(dest / "witness-links.csv", links)
    else:
        (dest / "witness-links.csv").write_text(
            "issue,mode,source,method,strength,target\n"
        )


if __name__ == "__main__":
    main()
