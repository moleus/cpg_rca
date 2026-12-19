from pathlib import Path
import subprocess, hashlib, os
from .report import by_key, save
from .data import root

model = "configurator/src/main/java/org/apache/felix/configurator/impl/model/"
impl = "cm.json/src/main/java/org/apache/felix/cm/json/impl/OrderedDictionary.java"
ordered = "org.apache.felix.cm.json.impl.OrderedDictionary"
plain = "java.util.Hashtable"


def run():
    pair = by_key("fifth-pairs")["FELIX-6386"]
    out = []
    for rev in ("parent", "fix"):
        folder = root / "persist" / rev
        folder.mkdir(exist_ok=True, parents=True)

        def extract(path):
            src = subprocess.check_output(
                ["git", "-C", root / "felix-dev.git", "show", pair[rev] + ":" + path]
            )
            target = folder / Path(path).name
            target.write_bytes(src)
            return target

        classes = folder / "base"
        lib = folder / "lib"
        files = [
            extract(model + c + ".java")
            for c in "AbstractState State Config ConfigList ConfigPolicy ConfigState".split()
        ]
        subprocess.run(
            [
                "javac",
                "-proc:none",
                "-d",
                classes,
                *files,
                "runtime/PersistedConfig.java",
            ],
            check=True,
        )
        subprocess.run(["javac", "-proc:none", "-d", lib, extract(impl)], check=True)
        path = folder / "state.ser"

        def execute(include, *args):
            cp = os.pathsep.join(map(str, [classes, lib] if include else [classes]))
            return (
                subprocess.check_output(
                    ["java", "-cp", cp, "PersistedConfig", args[0], path, *args[1:]],
                    text=True,
                )
                .strip()
                .split(" ", 1)
            )

        for rep in range(3):
            for source in (ordered, plain):
                for mode in ("write", "mutate"):
                    stored, alias = execute(True, mode, source)
                    digest = hashlib.sha256(path.read_bytes()).hexdigest()
                    for include in (True, False):
                        kind, result = execute(include, "read")
                        assert hashlib.sha256(path.read_bytes()).hexdigest() == digest
                        out.append(
                            dict(
                                issue="FELIX-6386",
                                revision=rev,
                                rep=rep,
                                input=source,
                                mode=mode,
                                stored=stored,
                                alias=alias,
                                visible=int(include),
                                observed=kind,
                                value=result,
                                sha256=digest,
                            )
                        )
                        if rep == 0:
                            print(
                                rev, source.split(".")[-1], mode, include, kind, result
                            )
    save("persist", out)


if __name__ == "__main__":
    run()
