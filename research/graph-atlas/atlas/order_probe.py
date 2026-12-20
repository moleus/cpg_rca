"""Change only compilation order within sets of conflicting top-level declarations."""

import os
import subprocess
import sys
from collections import Counter
from pathlib import Path

from . import coverage_replay as coverage
from .coverage_replay import Worker, original, root


def compile_probe(classes):
    coverage.build(classes)
    main = classes / "Whole.java"
    child = classes / "Coverage.java"
    text = main.read_text()
    hook = "var compiler=ToolProvider.getSystemJavaCompiler();"
    assert text.count(hook) == text.count("new Coverage(") == 1
    main.write_text(
        text.replace(hook, "OrderProbe.reorder(units); " + hook).replace(
            "new Coverage(", "new OrderProbe("
        )
    )
    text = Path("whole/Coverage.java").read_text()
    assert text.count("final class Coverage") == 1
    child.write_text(text.replace("final class Coverage", "class Coverage"))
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
            main,
            child,
            "whole/OrderProbe.java",
        ],
        check=True,
    )


class Capture:
    def __init__(self):
        self.types = {}
        self.unbound = Counter()
        self.calls = {}
        self.duplicate_errors = 0

    def record(self, raw):
        if raw.startswith(b"X\tcompiler.err.duplicate.class\t"):
            self.duplicate_errors = int(raw.rsplit(b"\t", 1)[1])
        if not raw.startswith(b"Y"):
            return
        kind, *fields = raw.decode().rstrip("\n").split("\t")
        if kind == "YX":
            name, *paths = fields
            assert name not in self.types and len(set(paths)) == len(paths) > 1
            self.types[name] = paths
        elif kind == "YM":
            self.unbound[tuple(fields)] += 1
        else:
            assert kind == "YC" and len(fields) == 6
            path, start, end, node, branch, target = fields
            key = path, int(start), int(end), node
            assert key not in self.calls and 0 <= int(start) < int(end), key
            self.calls[key] = branch, target

    def run(self, files, seeds, swap=None):
        os.environ.pop("WHOLE_SWAP", None)
        if swap:
            os.environ["WHOLE_SWAP"] = str(swap)
        worker = Worker(
            heap=int(os.getenv("ORIGINAL_HEAP", "5500")), cpus=1, extra=True
        )
        try:
            self.stats = worker.run(
                files, seeds, original.ninth_graph.prod, self.record
            )
        except BaseException:
            # Stop the producer if the consumer rejected a record mid-stream.
            # Waiting for the unread pipe to drain can mask the first failure.
            if worker.proc is not None and worker.proc.poll() is None:
                worker.proc.kill()
                worker.proc.wait()
            raise
        finally:
            worker.close()
            os.environ.pop("WHOLE_SWAP", None)
        assert (
            self.unbound.total() == self.stats["methods"] - self.stats["boundMethods"]
        )
        assert len(self.rescued()) == sum(
            self.stats.get(k, 0) for k in ("fromInitializer", "fromOuter", "fromLhs")
        )
        return self

    def rescued(self):
        return {k for k, (branch, _) in self.calls.items() if branch != "normal"}

    def groups(self):
        groups = []
        for paths in self.types.values():
            group = set(paths)
            for prev in groups.copy():
                if group & prev:
                    groups.remove(prev)
                    group.update(prev)
            groups.append(group)
        return sorted(sorted(g) for g in groups)


def source(s):
    return s not in ("unknown", "other")


def all_sites(before, after, conflicts):
    if os.getenv("ATLAS_ORDER_ALL") != "1":
        return {}
    left, right = before.calls, after.calls
    assert left.keys() == right.keys()
    for capture in before, after:
        targets = Counter(v for _, v in capture.calls.values() if not source(v))
        assert len(capture.calls) == capture.stats["sourceInvocations"]
        assert targets["unknown"] == capture.stats.get("siteUncertain", 0)
        assert targets["other"] == capture.stats.get("siteOther", 0)
        assert len(capture.calls) - targets.total() == capture.stats.get("siteSource", 0)
    counts = Counter()
    for site, (_, target) in left.items():
        area = "inside" if site[0] in conflicts else "outside"
        other = right[site][1]
        counts[area] += 1
        counts[area + "_unknown"] += target == "unknown"
        counts[area + "_unknown_after"] += other == "unknown"
        counts[area + "_changed"] += target != other
        counts[area + "_gained_source"] += not source(target) and source(other)
        counts[area + "_lost_source"] += source(target) and not source(other)
    # Keep identical column order even on the control with no conflicts.
    return {
        area + suffix: counts[area + suffix]
        for area in ("inside", "outside")
        for suffix in ("", "_unknown", "_unknown_after", "_changed",
                       "_gained_source", "_lost_source")
    }


def compare(key, before, after):
    assert before.types == after.types
    for field in ("parsed", "methods", "sourceInvocations", "syntax"):
        assert before.stats[field] == after.stats[field]
    assert before.stats["unvisitedSites"] == after.stats["unvisitedSites"] == 0
    conflicts = {p for group in before.groups() for p in group}
    old, new = before.rescued(), after.rescued()
    calls, other = before.calls, after.calls
    shared = calls.keys() & other.keys()
    assert {k for k in old | new if k[0] in conflicts} <= shared
    transitions = Counter()
    for site in old:
        binding = other.get(site, ("", "unobserved"))[1]
        transitions[
            "unobserved"
            if binding == "unobserved"
            else "source"
            if source(binding)
            else binding
        ] += 1
    assert transitions.total() == len(old)
    changed = [
        k
        for k in shared
        if source(calls[k][1]) and source(other[k][1]) and calls[k][1] != other[k][1]
    ]
    return {
        "issue": key,
        "java": before.stats["parsed"],
        "duplicate_types": len(before.types),
        "files": len(conflicts),
        "unbound": before.unbound.total(),
        "unbound_in_conflicts": sum(
            n for k, n in before.unbound.items() if k[0] in conflicts
        ),
        "now_bound": (before.unbound - after.unbound).total(),
        "lost_binding": (after.unbound - before.unbound).total(),
        "rescued": len(old),
        "in_conflicts": sum(k[0] in conflicts for k in old),
        "unknown_before": sum(calls[k][1] == "unknown" for k in old),
        "source_after": transitions["source"],
        "other_after": transitions["other"],
        "unknown_after": transitions["unknown"],
        "unobserved_after": transitions["unobserved"],
        "rescued_after": len(new),
        "still_rescued": len(new & old),
        "changed_source": len(changed),
        "changed_outside": sum(k[0] not in conflicts for k in changed),
        "duplicate_errors": before.duplicate_errors,
        "duplicate_errors_after": after.duplicate_errors,
        "enum_before": before.stats.get("orderEnumEnd", 0),
        "enum_after": after.stats.get("orderEnumEnd", 0),
        **all_sites(before, after, conflicts),
    }


def pair(key, files, seeds, dest, reference=None):
    before = Capture().run(files, seeds)
    if reference:
        for name in (
            "parsed",
            "methods",
            "boundMethods",
            "sourceInvocations",
            "digest",
        ):
            assert str(before.stats[name]) == reference[name], (key, name)
        assert len(before.rescued()) == int(reference["recovered"])
    groups = before.groups()
    swap = dest / "swap.tsv"
    swap.write_text("".join("\t".join(group) + "\n" for group in groups))
    after = Capture().run(files, seeds, swap)
    return compare(key, before, after), [
        {
            "issue": key,
            "name": name,
            "path": p,
            "unbound_before": sum(n for k, n in before.unbound.items() if k[0] == p),
            "unbound_after": sum(n for k, n in after.unbound.items() if k[0] == p),
            "rescued_before": sum(k[0] == p for k in before.rescued()),
            "rescued_after": sum(k[0] == p for k in after.rescued()),
        }
        for name, paths in sorted(before.types.items())
        for p in paths
    ]


def main():
    assert __debug__ and not os.getenv("WHOLE_PLACEBO")
    os.environ.update(GIT_NO_LAZY_FETCH="1", GIT_NO_REPLACE_OBJECTS="1")
    dest = root / "order-checkpoints"
    classes = dest / "classes"
    compile_probe(classes)
    os.environ["WHOLE_CLASSES"] = str(classes)
    original.ninth_graph.cache = root
    _, inputs, _ = original.observations()
    census = {r["issue"]: r for r in coverage.read(coverage.base / "census.csv")}
    rows = {
        r["issue"]: r for r in coverage.read(Path("whole/results/coverage/cases.csv"))
    }
    fixture = {
        "one/p/A.java": b"package p; class A {int f(){return 1;} int g(){int x=f();return x;}}",
        "two/p/A.java": b"package p; class A {int f(){return 2;} int g(){int x=f();return x;}}",
        "p/C.java": b"package p; class C {int call(A x){return x.g();}}",
    }
    control, _ = pair("duplicate", fixture, {}, dest)
    assert control["duplicate_types"] == control["changed_outside"] == 1, control
    assert control["source_after"] == control["rescued"] == 1, control
    fixture["two/p/A.java"] = fixture["two/p/A.java"].replace(
        b"package p;", b"package q;"
    )
    unique, _ = pair("distinct", fixture, {}, dest)
    assert not any(
        unique[k] for k in ("duplicate_types", "rescued", "changed_source", "unbound")
    )
    enums = {f"{part}/p/A.java": b"package p; class A {enum E { INSTANCE; }}"
             for part in ("one", "two")}
    enum_case, _ = pair("bare-enum", enums, {}, dest)
    assert enum_case["duplicate_types"] == 1
    assert enum_case["enum_before"] == enum_case["enum_after"] == 2, enum_case
    cases, paths = [control, unique], []
    for key in sys.argv[2:] or ["FLINK-22820"]:
        record, files = pair(
            key, original.ninth_graph.sources(census[key]), inputs[key], dest, rows[key]
        )
        cases.append(record)
        paths.extend(files)
        print(record, flush=True)
    original.save(dest / "cases.csv", cases)
    if paths:
        original.save(dest / "paths.csv", paths)


if __name__ == "__main__":
    main()
