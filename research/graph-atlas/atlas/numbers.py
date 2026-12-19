from .data import root
from .report import by_key, save
from .runtime import run


def probe():
    exports = "--add-exports=java.base/jdk.internal.org.objectweb.asm=ALL-UNNAMED"
    rows = []
    for rev in ["parent", "fix"]:
        work = root / "numbers" / rev
        work.mkdir(parents=True, exist_ok=True)
        pair = by_key("zookeeper")["ZOOKEEPER-4843"]
        prefix = "zookeeper-jute/src/main/java/org/apache/jute/"
        sources = []
        for (
            name
        ) in "Record InputArchive OutputArchive Index BinaryInputArchive".split():
            path = work / (name + ".java")
            path.write_text(
                run(
                    "git",
                    "-C",
                    root / "zookeeper.git",
                    "show",
                    pair[rev] + ":" + prefix + path.name,
                )
            )
            sources.append(path)
        stub = work / "InterfaceAudience.java"
        stub.write_text(
            "package org.apache.yetus.audience; public class InterfaceAudience { public @interface Public {} }"
        )
        sources.append(stub)
        run(
            "javac",
            exports,
            "-proc:none",
            "-g",
            "-d",
            work,
            *sources,
            "runtime/Numbers.java",
            "runtime/ObserveNumbers.java",
        )

        def command(upper, extra):
            return [
                "java",
                "-Xmx48m",
                "-cp",
                work,
                "-Djute.maxbuffer=" + str(upper),
                "-Dzookeeper.jute.maxbuffer.extrasize=" + str(extra),
                "Numbers",
            ]

        cases = [
            (1024, 1024),
            (1 << 30, 1 << 30),
            (1 << 30, 1024),
            (1024, 1 << 30),
            (1024, 1),
        ]
        reference = {params: run(*command(*params)).splitlines() for params in cases}
        run(
            "java",
            "-Xmx48m",
            "-cp",
            work,
            exports,
            "ObserveNumbers",
            work / "org/apache/jute/BinaryInputArchive.class",
        )
        for (upper, extra), plain in reference.items():
            samples = [run(*command(upper, extra)).splitlines() for _ in range(3)]
            lines = samples[0]
            assert lines == samples[1] == samples[2]
            assert [line for line in lines if not line.startswith("edge ")] == plain
            for line in lines:
                tag, rest = line.split(" ", 1)
                if tag == "case":
                    rows.append(
                        dict(
                            revision=rev,
                            upper=upper,
                            extra=extra,
                            mode=rest,
                            result="",
                            frames=[],
                            edges=[],
                        )
                    )
                elif tag == "edge":
                    rows[-1]["edges"].append(rest)
                elif tag == "frame":
                    rows[-1]["frames"].append(rest)
                else:
                    assert tag == "result"
                    rows[-1]["result"] = rest
    for r in rows:
        mode = r["mode"]
        configured = mode in ("default", "after_property_change")
        limit = 1 << 30 if mode == "override_large" else 1024
        a, b = (r["upper"], max(1024, r["extra"])) if configured else (limit, limit)
        overflow = a + b >= 1 << 31
        n = 8 if mode == "short_payload" else 16
        error = overflow and r["revision"] == "parent"
        assert r["result"] == ("Unreasonable length = 16" if error else str(n))
        assert r["frames"] == (["checkLength:166", "readBuffer:127"] if error else [])
        events = [e.split(" ", 1)[1] for e in r["edges"]]
        assert ("getstatic maxBuffer " + str(a) in events) == configured
        assert ("getstatic extraMaxBuffer " + str(b) in events) == configured
        assert "store slot2 " + str(n) in events and "load slot1 " + str(n) in events
        if r["revision"] == "parent":
            assert "sum int " + str(a + b - (2**32 if overflow else 0)) in events
            for name, value in [("maxBufferSize", a), ("extraMaxBufferSize", b)]:
                assert events.index(
                    "putfield " + name + " " + str(value)
                ) < events.index("getfield " + name + " " + str(value))
        else:
            assert "getfield totalBufferSize " + str(min(2**31 - 1, a + b)) in events
        for field in ("edges", "frames"):
            r[field] = " | ".join(r[field])
    assert len(rows) == 50
    save("numbers", rows)


if __name__ == "__main__":
    probe()
