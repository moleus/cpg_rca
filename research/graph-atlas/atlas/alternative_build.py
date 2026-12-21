"""Generate scratch observer classes. Never modify the registered runner."""

import subprocess
import sys
from pathlib import Path


def build(dest):
    dest.mkdir(exist_ok=True, parents=True)
    src = []
    for name in ("VariableGraph", "Whole", "Coverage", "VariableCoverage"):
        path = Path("runtime" if name == "VariableGraph" else "whole", name + ".java")
        text = path.read_text()
        assert text.count("final class " + name + " extends ") == 1
        text = text.replace(
            "final class " + name + " extends ", "class " + name + " extends "
        )
        if name == "Whole":
            for old, new, count in (
                ("new Whole(", "new Alternatives(", 1),
                ('String owner="";', 'String owner=""; int enclosing;', 1),
                (
                    "                return super.visitMethod(t,v);",
                    "                int old=enclosing; enclosing=id; try {return super.visitMethod(t,v);} finally {enclosing=old;}",
                    1,
                ),
                (
                    "explicitCalls.add(t);",
                    "((Alternatives)Whole.this).note(u,t,enclosing); explicitCalls.add(t);",
                    2,
                ),
            ):
                assert text.count(old) == count
                text = text.replace(old, new)
        f = dest / path.name
        f.write_text(text)
        src.append(f)
    src.extend(
        Path("whole", k + ".java")
        for k in ("Alternatives", "Extra", "LoopLinks", "Detail", "Placebo")
    )
    subprocess.run(
        [
            "java",
            "-m",
            "jdk.compiler/com.sun.tools.javac.Main",
            "-proc:none",
            "-cp",
            dest,
            "-d",
            dest,
            *src,
        ],
        check=True,
    )


if __name__ == "__main__":
    build(Path(sys.argv[1]))
