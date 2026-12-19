import subprocess
from .data import root, queries
from .report import by_key, save
from .variables import build, computations, effects


def main():
    key = "FLINK-10482"
    pair = by_key("flink")[key]
    out = []
    witnesses = []
    for rev in ("parent", "fix"):
        dest = root / "counts" / rev
        dest.mkdir(exist_ok=True, parents=True)
        for rel in [
            "flink-runtime/src/main/java/org/apache/flink/runtime/checkpoint/CheckpointStatsCounts.java",
            "flink-core/src/main/java/org/apache/flink/util/Preconditions.java",
        ]:
            (dest / rel.rsplit("/", 1)[1]).write_bytes(
                subprocess.check_output(
                    ["git", "-C", root / "flink.git", "show", pair[rev] + ":" + rel]
                )
            )
        for stub, code in {
            "Nullable": "package javax.annotation; public @interface Nullable {}",
            "Internal": "package org.apache.flink.annotation; public @interface Internal {}",
            "Logger": "package org.slf4j; public interface Logger { void warn(String message); }",
            "LoggerFactory": "package org.slf4j; public class LoggerFactory { public static Logger getLogger(Class<?> c) { return s -> {}; } }",
        }.items():
            (dest / (stub + ".java")).write_text(code + "\n")
        subprocess.run(
            [
                "javac",
                "-proc:none",
                "-g",
                "-d",
                dest,
                *sorted(dest.glob("*.java")),
                "runtime/CountProbe.java",
            ],
            check=True,
        )
        g = build(dest, root / "vars")
        assert g.errors == 0
        if rev == "parent":
            for action in ("Completed", "Failed", "InProgress"):
                start = g.locate(
                    method="increment" + action + "Checkpoints",
                    kind="write",
                    name="numInProgressCheckpoints",
                )
                leaf = g.locate(method="checkArgument", kind="throw", line=139)
                path = g.search([start], effects)[leaf]
                assert leaf not in g.search([start], computations)
                assert {"store", "load", "argument", "condition", "control"} <= {
                    r for j, r in path
                }

                def site(i):
                    n = g.nodes[i]
                    return f"{n.file}/{n.method}@{n.line}.{n.column}/{n.kind}/{n.name}"

                witnesses.append(
                    dict(
                        operation=action,
                        path=site(start)
                        + "".join(" -" + r + "-> " + site(j) for j, r in path),
                    )
                )
        trials = [
            subprocess.check_output(
                ["java", "-cp", dest, "org.apache.flink.runtime.checkpoint.CountProbe"],
                text=True,
            )
            for _ in range(3)
        ]
        assert trials[0] == trials[1] == trials[2]
        for line in trials[0].splitlines():
            n, ops, apart, trace, caught, completed, failed, value, result, stack = (
                line.split("\t")
            )
            n = int(n)
            raw = [n - i for i in range(len(ops) + 1)]
            expected = raw if rev == "parent" else [max(0, k) for k in raw]
            assert list(map(int, trace.split("/"))) == expected
            assert int(caught) == (max(0, -raw[-1]) if rev == "parent" else 0)
            accepted = ops[:n] if rev == "parent" else ops
            assert (int(completed), int(failed)) == (
                accepted.count("C"),
                accepted.count("F"),
            )
            assert int(value) == (0 if apart == "true" else expected[-1])
            bad = int(value) < 0
            assert result == (
                "Negative number of in progress checkpoints" if bad else "ok"
            )
            assert stack == (
                "checkArgument@139/<init>@72/createSnapshot@177" if bad else ""
            )
            if bad:
                desc = queries()[key]["description"]
                assert all(
                    k in desc
                    for k in [
                        result,
                        "Preconditions.java:139",
                        "CheckpointStatsCounts.java:72",
                        "CheckpointStatsCounts.java:177",
                    ]
                )
            out.append(
                dict(
                    issue=key,
                    revision=rev,
                    started=n,
                    terminals=ops,
                    separate=apart,
                    writer_trace=trace,
                    earlier_errors=caught,
                    completed=completed,
                    failed=failed,
                    read_value=value,
                    result=result,
                    frames=stack,
                )
            )
    assert len(out) == 180
    save("counts", out)
    save("counts-paths", witnesses)
    print("errors", sum(bool(r["frames"]) for r in out))


if __name__ == "__main__":
    main()
