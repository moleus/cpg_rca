"""Run a controlled cache fill between the initial read and the monitor acquisition."""

import csv
import hashlib
import subprocess
import sys
import tempfile
from pathlib import Path

source = "lens-cube/src/main/java/org/apache/lens/cube/metadata/CubeMetastoreClient.java"
pins = {
    "parent": "e5bfa7068939c09a1bd33a08a9a7aacd14f50f6a4c106a4bb5162611cec3d93c",
    "fix": "ae095772b78d9a4a3c3a616a9e90e354a84b71a73b3a8bfb92fcb322ecdd6cce",
}
modes = ("cold", "warm", "same", "other", "disabled", "missing_metadata")


def methods(root):
    with open("results/ninth-pairs.csv") as f:
        (case,) = (r for r in csv.DictReader(f) if r["issue"] == "LENS-439")
    repo = root / "ninth/lens.git"
    cmd = ["git", "--no-replace-objects", "-C", repo]
    assert subprocess.check_output(
        cmd + ["rev-parse", case["fix"] + "^"], text=True
    ).strip() == case["parent"]
    out = {}
    for version, sha in pins.items():
        raw = subprocess.check_output(
            cmd + ["cat-file", "blob", case[version] + ":" + source]
        )
        assert hashlib.sha256(raw).hexdigest() == sha
        lines = raw.decode("utf-8").splitlines()
        offset = 2 if version == "fix" else 0
        out[version] = {
            1084: lines[1083 : 1103 + offset],
            1170 + offset: lines[1169 + offset : 1180 + offset],
            1208 + offset: lines[1207 + offset : 1211 + offset],
        }
    old, new = out.values()
    assert old[1170] == new[1172] and old[1208] == new[1210]
    assert new[1084][12:14] == [
        "          } else {",
        "            tbl = allHiveTables.get(tableName);",
    ]
    assert old[1084] == new[1084][:12] + new[1084][14:]
    return out


def expected(version, mode):
    offset = 2 if version == "fix" else 0
    blocked = mode in ("same", "other", "disabled")
    stale = mode == "same" and not offset
    failure = stale or mode == "missing_metadata"
    loads = 0 if mode == "missing_metadata" else 2 if mode in ("other", "disabled") else 1
    return ",".join(
        map(
            str,
            [
                mode,
                int(blocked),
                "NPE" if failure else "OK",
                1209 + offset if failure else 0,
                1177 + offset if failure else 0,
                int(not stale),
                loads,
                int(mode != "disabled"),
            ],
        )
    )


def main(root):
    template = Path("runtime/CacheProbe.java.in").read_text().splitlines()
    result = []
    for version, snippets in methods(root).items():
        program = template.copy()
        for start, lines in snippets.items():
            assert len(program) < start
            program.extend([""] * (start - len(program) - 1))
            program.extend(lines)
        program.append("}")
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / "CubeMetastoreClient.java"
            path.write_text("\n".join(program) + "\n")
            subprocess.run(
                ["javac", "-g:lines,source", "-proc:none", "-d", work, path],
                check=True,
                timeout=45,
            )
            for repeat in range(1, 4):
                cmd = [
                    "java", "-XX:ActiveProcessorCount=1", "-Xmx96m", "-cp", work,
                    "CubeMetastoreClient", *modes,
                ]
                rows = subprocess.check_output(cmd, text=True, timeout=35).splitlines()
                assert rows == [expected(version, mode) for mode in modes], rows
                result.extend(f"{version},{repeat},{row}" for row in rows)
    assert len(result) == 36
    print("version,repeat,mode,blocked,result,top,caller,parameter_reads,loads,key_present")
    print("\n".join(result))


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    main(Path(sys.argv[1]))
