"""Build the registered graph worker in an empty directory, without project classes."""
import hashlib
from pathlib import Path
import subprocess
import sys


def build(dest):
    assert __debug__ and dest.is_absolute() and not dest.exists()
    dest.mkdir()
    inputs = []
    for name in ("VariableGraph", "Whole", "Coverage"):
        path = Path("runtime" if name == "VariableGraph" else "whole", name + ".java")
        source = path.read_text()
        assert source.count("final class " + name + " extends ") == 1
        source = source.replace("final class " + name + " extends ", "class " + name + " extends ")
        if name == "Whole":
            assert source.count("new Whole(") == 1
            source = source.replace("new Whole(", "new VariableCoverage(")
        (dest / path.name).write_text(source)
        inputs.append(dest / path.name)
    inputs.extend(Path("whole", x + ".java") for x in
                  ("VariableCoverage", "Detail", "Extra", "Placebo", "LoopLinks", "LoopControl"))
    subprocess.run(["java", "-Xmx512m", "-XX:ActiveProcessorCount=2", "-m",
                    "jdk.compiler/com.sun.tools.javac.Main", "-proc:none", "-d", dest, *inputs], check=True)
    assert (dest / "VariableCoverage.class").exists()
    for path in sorted(dest.glob("*.class")):
        print(hashlib.sha256(path.read_bytes()).hexdigest(), " " + path.name)


if __name__ == "__main__":
    build(Path(sys.argv[1]))
