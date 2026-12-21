"""Replay a pinned Guava callback on controlled inputs without launching Drill."""

import hashlib
import subprocess
import sys
import tempfile
from pathlib import Path

JAR = "d664fbfc03d2e5ce9cab2a44fb01f1d0bf9dfebeccc1a473b1f9ea31f79f6f99"
PATH = "contrib/storage-hive/core/src/main/java/org/apache/drill/exec/store/hive/DrillHiveMetaStoreClient.java"
PAIR = [
    (
        "parent",
        "03e8f9f3e01c56a9411bb4333e4851c92db6e410",
        "2a1b731e38e41cd70ce990e411917a74497e825bf2524c64771c73484b7f3644",
        218,
        0,
    ),
    (
        "fix",
        "ca3733e38197f77c6bd7f8b7e03cdd9f5dd87f18",
        "571334e73d6dc53a5a7d1768cfaa2516ab7405af83102e3d78bb6cc1198d823b",
        222,
        8,
    ),
]


def expectation(stage, scenario):
    if scenario == "warm":
        return ["success", "", "false", "false", "false"]
    plain, again = "get", "get close reconnect get"
    outcome, events = {
        "cold": ("success", plain),
        "wrapped": ("MetaException", plain)
        if stage == "parent"
        else ("success", again),
        "persistent": ("MetaException", plain if stage == "parent" else again),
        "raw": ("success", again) if stage == "parent" else ("TException", plain),
    }[scenario]
    return [outcome, events, "true", "true", "true"]


def run(repo, jar):
    if not __debug__:
        raise RuntimeError("Enable assertions")
    assert hashlib.sha256(jar.read_bytes()).hexdigest() == JAR
    git = ["git", "-C", repo]
    assert (
        subprocess.check_output(
            git + ["rev-parse", PAIR[1][1] + "^1"], text=True
        ).strip()
        == PAIR[0][1]
    )
    fixture = Path("runtime/LoaderProbe.java.in").read_text()
    measured = []
    for stage, revision, digest, last, shift in PAIR:
        blob = subprocess.check_output(
            git + ["cat-file", "blob", revision + ":" + PATH]
        )
        assert hashlib.sha256(blob).hexdigest() == digest
        lines = blob.decode().splitlines()
        assert "databases = cacheBuilder.build(new DatabaseLoader());" in lines[171]
        code = fixture.replace("@HELPER@", "\n".join(lines[202:last]))
        code = code.replace("@READER@", "\n".join(lines[438 + shift : 445 + shift]))
        code = code.replace("@LOADER@", "\n".join(lines[473 + shift : 484 + shift]))
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "DrillHiveMetaStoreClient.java"
            src.write_text(code)
            subprocess.run(
                [
                    "java",
                    "-m",
                    "jdk.compiler/com.sun.tools.javac.Main",
                    "-proc:none",
                    "-cp",
                    jar,
                    "-d",
                    tmp,
                    src,
                ],
                check=True,
                timeout=60,
            )
            result = subprocess.check_output(
                ["java", "-cp", f"{tmp}:{jar}", "DrillHiveMetaStoreClient", stage],
                text=True,
                timeout=30,
            )
        records = result.splitlines()
        for name, line in zip(
            ("warm", "cold", "wrapped", "raw", "persistent"), records, strict=True
        ):
            assert line.split(",") == [stage, name, *expectation(stage, name)], line
        measured.extend(records)
    print("stage,scenario,outcome,calls,helper,loader,load_sync")
    print("\n".join(measured))


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]).resolve())
