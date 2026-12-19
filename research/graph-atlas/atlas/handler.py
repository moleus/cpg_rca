"""Trace explicit exceptions through source calls into observed catch blocks."""

import csv
import os
import subprocess
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

from .witness import ranks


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
    for token, extra in [
        ("final boolean dump;", "Handler handler;"),
        ("g.bindMethods();", "g.handler=new Handler(g,task.getTypes());"),
        ("logRoots.add(id);", ""),
        ('forward.add(current,target,"calls");', "handler.call(current,target);"),
        ("for (var u:parsed) g.scan(u,null);", "g.handler.run();"),
    ]:
        assert body.count(token) == 1
        if extra:
            body = body.replace(token, token + extra)
        else:
            body = body.replace(
                token,
                "{ logRoots.add(id); handler.scope(true); }\n"
                'if (t instanceof ThrowTree ex && op.equals("throw")) handler.thrown(ex,id);',
            )
    source = classes / "Whole.java"
    source.write_text(body)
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
            "whole/Handler.java",
        ],
        check=True,
    )


def collect(worker, files, seeds, prod):
    metrics, methods, base_dist, eligible = {}, {}, {}, set()
    routes = {"typed": {}, "raw": {}}

    def accept(line):
        if line.startswith(b"H\t"):
            _, key, value = line.decode().strip().split("\t")
            assert key not in metrics
            metrics[key] = int(value)
        elif line.startswith(b"J\t"):
            _, tag, idx, dist, direct = line.decode().strip().split("\t")
            i = int(idx)
            assert i not in routes[tag] and int(dist) > 0
            routes[tag][i] = (int(dist), int(direct))
        elif line.startswith(b"R\t"):
            _, node, name, *cols = line.decode().rstrip("\n").split("\t")
            i = int(node)
            methods[i] = name
            base_dist[i] = int(cols[9])
            if int(cols[6]) == 0 and prod(name.rsplit(":", 1)[0]):
                eligible.add(i)

    stats = worker.run(files, seeds, prod, accept)
    assert metrics.keys() >= {"observed", "declared", "unknown", "skipped"}
    if not metrics["observed"]:
        metrics.update(raw=0, typed=0)
    assert metrics["typed"] <= metrics["raw"] <= metrics["declared"]
    assert routes["typed"].keys() <= routes["raw"].keys() <= methods.keys()
    for i, (depth, direct) in routes["typed"].items():
        raw, origin = routes["raw"][i]
        assert raw <= depth and (not direct or 0 < origin <= direct)
    return stats, metrics, routes, methods, base_dist, eligible


def controls(worker):
    programs = {
        "direct": ("leaf();", "RuntimeException", True, True),
        "two_calls": ("relay();", "RuntimeException", True, True),
        "multi": (
            "leaf();",
            "IllegalArgumentException | IllegalStateException",
            True,
            True,
        ),
        "wrong_type": ("leaf();", "IllegalStateException", True, False),
        "shadow": ("swallow();", "RuntimeException", True, False),
        "local_shadow": (
            "try {leaf();} catch (IllegalArgumentException e) {}",
            "RuntimeException",
            True,
            False,
        ),
        "sibling": ("other();", "RuntimeException", False, False),
        "deferred": ("Runnable r=()->leaf();", "RuntimeException", False, False),
        "after": ("other();", "RuntimeException", False, False),
        "cycle": ("repeat(true);", "RuntimeException", True, True),
        "no_log": ("leaf();", "RuntimeException", False, False),
    }
    out = []
    for case, (body, caught, broad, typed) in programs.items():
        src = """class Fixture {{
static void error(Object o){{}}
static int origin(){{return 0;}}
static void leaf(){{ if (origin()==0) throw new IllegalArgumentException(); }}
static void relay(){{ leaf(); }}
static void other(){{}}
static void swallow(){{ try {{ leaf(); }} catch(IllegalArgumentException e){{}} }}
static void repeat(boolean b){{ if(b) repeat(false); else leaf(); }}
static void run(){{ try {{ {} }} catch ({} ex) {{ {} }} {} }}
}}""".format(
            body,
            caught,
            "other();" if case == "no_log" else "error(ex);",
            "leaf();" if case == "after" else "",
        )
        stats, metrics, routes, names, _, ok = collect(
            worker,
            {"Fixture.java": src.encode()},
            {"anchors": ["Fixture.java:9-9 run"]},
            lambda p: True,
        )
        assert stats["syntax"] == stats["diagnostics"] == 0, (case, stats)
        row = {"case": case, "catches": metrics["observed"]}
        for tag, expected in [("raw", broad), ("typed", typed)]:
            for name in ("leaf", "origin"):
                (i,) = (i for i in ok if names[i].endswith(" " + name))
                depth, direct = routes[tag].get(i, (0, 0))
                assert (depth > 0) == expected, (case, tag, name, depth)
                assert (direct > 0) == (expected and name == "leaf")
                if name == "leaf" and expected:
                    assert direct == (
                        3 if case in {"two_calls", "shadow", "cycle"} else 2
                    )
                row[tag + "_" + name] = depth
        out.append(row)
    return out


def select(route, eligible, base, column):
    support = {i: route[i][column] for i in eligible & route.keys() if route[i][column]}
    top = sorted(support, key=lambda i: (support[i], -base[i]))
    if len(top) > 2:
        cutoff = (support[top[2]], -base[top[2]])
        top = [i for i in top[:2] if (support[i], -base[i]) < cutoff]
    return support, set(top)


def evaluate(worker, k, case, ref, census):
    from .ninth_graph import observations, prod, sources
    from .ninth_score import read_inputs

    stats, metrics, routes, methods, dist, eligible = collect(
        worker, sources(census), observations(k, "all"), prod
    )
    assert stats["digest"] == ref["digest"] and stats["parsed"] == int(ref["parsed"])
    assert len(methods) == int(ref["declarations"])
    prior, gold = read_inputs(k, case)
    counts = Counter(methods.values())
    eligible = {i for i in eligible if counts[methods[i]] == 1}
    for i, name in enumerate(sorted(prior.keys() - counts.keys()), len(methods) + 1):
        methods[i] = name
    base = {i: prior.get(name, 0.0) for i, name in methods.items()}
    truth = {i for i, name in methods.items() if name in gold and counts[name] == 1}
    assert len(base) == int(ref["pool"]) and len(truth) == int(ref["gold"]) == int(
        ref["mapped"]
    )
    distance = {
        i: value + (0.32 / (3 + dist[i]) if dist.get(i, -1) > 0 else 0)
        for i, value in base.items()
    }
    assert ranks(base, truth) == int(ref["initialized"]) and ranks(
        distance, truth
    ) == int(ref["distance"])
    row = {
        field: ref[field]
        for field in (
            "issue",
            "repo",
            "unique",
            "outside",
            "digest",
            "parsed",
            "pool",
            "mapped",
            "initialized",
            "distance",
            "receiver_targets",
            "deep_receiver_targets",
        )
    }
    row.update(metrics)
    links = []
    for mode in ("raw", "typed"):
        for col, suffix in enumerate(("_flow", "_throw")):
            tag = mode + suffix
            support, selected = select(routes[mode], eligible, base, col)
            scores = {i: (i in selected, s) for i, s in base.items()}
            row[tag + "_pool"] = len(support)
            row[tag + "_targets"] = len(truth & support.keys())
            row[tag + "_picked"] = len(selected)
            row[tag + "_correct"] = len(truth & selected)
            row[tag] = ranks(scores, truth)
            for i in sorted(selected | (truth & support.keys())):
                links.append(
                    {
                        "issue": k,
                        "mode": tag,
                        "method": i,
                        "depth": support[i],
                        "promoted": int(i in selected),
                        "target": int(i in truth),
                        "receiver": dist[i],
                    }
                )
    return row, links


def main():
    from .ninth import dest, wave, write_csv
    from .ninth_graph import Worker, by_key

    def table(name):
        with (Path("whole/results") / wave / (name + ".csv")).open() as f:
            rows = list(csv.DictReader(f))
        unique = {r["issue"]: r for r in rows if int(r["primary"])}
        assert len(unique) == {"ninth": 32, "tenth": 41, "eleventh": 45}[wave]
        return unique

    cases, reference = table("eligibility"), table("all-audit")
    assert cases.keys() == reference.keys()
    census = by_key(wave + "-census")
    results, links = [], []
    with TemporaryDirectory(dir=dest) as scratch:
        compile_observer(Path(scratch))
        os.environ["WHOLE_CLASSES"] = scratch
        worker = Worker(heap=3072, cpus=1, extra=True)
        try:
            write_csv(dest / "handler-controls.csv", controls(worker))
            for k in sorted(cases):
                row, ledger = evaluate(worker, k, cases[k], reference[k], census[k])
                results.append(row)
                links.extend(ledger)
                print(k, len(results), len(cases), flush=True)
        finally:
            worker.close()
    assert len(results) == len(cases)
    write_csv(dest / "handler.csv", results)
    if links:
        write_csv(dest / "handler-links.csv", links)
    else:
        (dest / "handler-links.csv").write_text(
            "issue,mode,method,depth,promoted,target,receiver\n"
        )


if __name__ == "__main__":
    main()
