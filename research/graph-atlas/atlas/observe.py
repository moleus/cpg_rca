import os, hashlib, subprocess
from .persist import plain, ordered
from .data import root
from .report import read, save


def run():
    control = {
        (r["revision"], r["input"]): r["sha256"]
        for r in read("persist")
        if r["mode"] == "write"
    }
    out = []
    for rev in ("parent", "fix"):
        folder = root / "persist" / rev
        classes = folder / "base"
        subprocess.run(
            [
                "javac",
                "-proc:none",
                "-cp",
                classes,
                "-d",
                classes,
                "runtime/ObserveStream.java",
            ],
            check=True,
        )
        for source in (ordered, plain):
            for rep in range(3):
                path = folder / "observation.ser"
                cp = os.pathsep.join(map(str, [classes, folder / "lib"]))
                data = subprocess.check_output(
                    ["java", "-cp", cp, "ObserveStream", source, path], text=True
                )
                observed, alias, frames = data.strip().split()
                digest = hashlib.sha256(path.read_bytes()).hexdigest()
                assert control[rev, source] == digest
                assert (
                    frames
                    == "Config.writeObject/ConfigList.writeObject/AbstractState.writeObject"
                )
                assert alias == ("true" if rev == "parent" else "false")
                out.append(
                    dict(
                        issue="FELIX-6386",
                        revision=rev,
                        rep=rep,
                        input=source,
                        actual=observed,
                        same_object=alias,
                        frames=frames,
                        sha256=digest,
                    )
                )
    save("observed-paths", out)


if __name__ == "__main__":
    run()
