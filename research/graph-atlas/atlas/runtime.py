import subprocess
from .data import root
from .report import by_key, save


def run(*args):
    return subprocess.check_output(args, text=True)


def main():
    exports = "--add-exports=java.base/jdk.internal.org.objectweb.asm=ALL-UNNAMED"
    cases = [
        (
            "zookeeper",
            "ZOOKEEPER-4843",
            "zookeeper-jute/src/main/java/org/apache/jute/",
            "Record InputArchive OutputArchive Index BinaryInputArchive",
        ),
        (
            "flink",
            "FLINK-38704",
            "flink-annotations/src/main/java/org/apache/flink/annotation/",
            "Public",
        ),
        (
            "flink",
            "FLINK-38704",
            "flink-metrics/flink-metrics-core/src/main/java/org/apache/flink/metrics/",
            "MetricConfig",
        ),
    ]
    rows = []
    for rev in ["parent", "fix"]:
        work = root / "probe" / rev
        work.mkdir(parents=True, exist_ok=True)
        src = []
        for p, k, prefix, names in cases:
            sha = by_key(p)[k][rev]
            for name in names.split():
                path = work / (name + ".java")
                path.write_text(
                    run(
                        "git",
                        "-C",
                        root / (p + ".git"),
                        "show",
                        sha + ":" + prefix + path.name,
                    )
                )
                src.append(path)
        stub = work / "InterfaceAudience.java"
        stub.write_text(
            "package org.apache.yetus.audience; public class InterfaceAudience { public @interface Public {} }"
        )
        run(
            "javac",
            exports,
            "-proc:none",
            "-g",
            "-d",
            work,
            *src,
            stub,
            "runtime/Probe.java",
            "runtime/Observe.java",
        )
        cmd = ["java", "-Xmx96m", "-cp", work]
        plain = run(*cmd, "Probe").splitlines()
        run(
            *cmd,
            exports,
            "Observe",
            work / "org/apache/jute/BinaryInputArchive.class",
            work / "org/apache/flink/metrics/MetricConfig.class",
            work / "Probe.class",
        )
        events = run(*cmd, "Probe").splitlines()
        assert plain == [x for x in events if not x.startswith("edge ")]
        expected = [
            "16",
            "Unreasonable length = 16" if rev == "parent" else "16",
            "9999",
            "default" if rev == "parent" else "9999",
            "default",
        ]
        assert [x[7:] for x in plain if x.startswith("result ")] == expected
        current = None
        for line in events:
            if line.startswith("case "):
                current = line[5:]
                edges = []
            elif line.startswith("result "):
                rows.append(
                    dict(
                        revision=rev,
                        case=current,
                        result=line[7:],
                        edges=" | ".join(edges),
                    )
                )
                current = None
            elif (
                current
                and line.startswith("edge ")
                and not line.startswith("edge Probe.main:")
                or (current and ".put" in line)
            ):
                edges.append(line[5:])
        observations = {
            r["case"]: r["edges"].split(" | ") for r in rows if r["revision"] == rev
        }
        calls = []
        for t in ["String", "Integer"]:
            edges = observations["metric_" + t]
            assert [v for v in edges if v.startswith("type ")] == [
                "type java.lang." + t
            ]
            calls.append([v for v in edges if " call " in v])
        assert calls[0] and calls[0] == calls[1]
        assert not any(
            v.startswith("type ") or ".put" in v for v in observations["metric_missing"]
        )
    save("runtime", rows)


if __name__ == "__main__":
    main()
