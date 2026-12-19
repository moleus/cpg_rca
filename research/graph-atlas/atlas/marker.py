import re
import subprocess
from pathlib import Path
from .data import root
from .report import by_key, save


def method(source, name):
    found = re.findall(
        r"^    (?:protected|public) (?:void|boolean) " + name + r"\(.*?^    }",
        source,
        re.S | re.M,
    )
    assert len(found) == 1, name
    return found[0]


def run():
    pair = by_key("reserve-pairs")["TEZ-1912"]
    records = []
    for rev in ("parent", "fix"):

        def get(suffix):
            base = "tez-runtime-library/src/main/java/org/apache/tez/runtime/library/common/"
            return subprocess.check_output(
                [
                    "git",
                    "-C",
                    root / "tez.git",
                    "show",
                    pair[rev] + ":" + base + suffix + ".java",
                ],
                text=True,
            )

        shared = get("sort/impl/IFile")
        sub = get("shuffle/orderedgrouped/InMemoryWriter")
        src = Path("runtime/MarkerProbe.java.in").read_text()
        constants = re.findall(r"public static final int \w+_MARKER = -\d+;", shared)
        assert len(constants) == 3
        src = src.replace("@CONSTANTS@", "\n".join(constants))
        for placeholder, names in [
            (
                "@READ@",
                ["readValueLength", "readKeyValueLength", "positionToNextRecord"],
            ),
            ("@WRITE@", ["writeKVPair", "writeValue", "writeRLE", "writeValueMarker"]),
        ]:
            src = src.replace(placeholder, "\n".join(method(shared, n) for n in names))
        close = re.findall(r"^  public void close\(.*?^  }", sub, re.M | re.S)
        assert len(close) == 1
        dest = root / "marker-probe" / rev
        dest.mkdir(exist_ok=True, parents=True)
        path = dest / "MarkerProbe.java"
        path.write_text(src.replace("@CLOSE@", close[0]))
        subprocess.run(["javac", "-proc:none", "-d", dest, path], check=True)
        samples = [
            subprocess.check_output(
                ["java", "-Xmx48m", "-cp", dest, "MarkerProbe"], text=True, timeout=10
            )
            for _ in range(3)
        ]
        assert len(set(samples)) == 1
        for line in samples[0].splitlines():
            keys, mode, stream, offset, remaining, k, v, status = line.split(",")
            terminal = len(keys) >= 2 and keys[-1] == keys[-2]
            fail = terminal and (
                mode == "remove" or (mode == "native" and rev == "parent")
            )
            assert status == ("negative_length" if fail else "ok")
            assert (int(remaining), int(k), int(v)) == (
                (1, -2, -1) if fail else (0, -1, -1)
            )
            records.append(
                dict(
                    revision=rev,
                    keys=keys,
                    mode=mode,
                    hex=stream,
                    offset=offset,
                    unread=remaining,
                    key_length=k,
                    value_length=v,
                    outcome=status,
                )
            )
    assert len(records) == 24
    for r in records:
        if r["mode"] != "native":
            (other,) = [
                s
                for s in records
                if s["mode"] == "native"
                and s["keys"] == r["keys"]
                and s["revision"] != r["revision"]
            ]
            assert r["hex"] == other["hex"]
    save("marker", records)


if __name__ == "__main__":
    run()
