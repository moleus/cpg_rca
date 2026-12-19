import subprocess, sys
from pathlib import Path
from .report import read
from .variable_inputs import base


def population():
    return read("through-seven") + [
        r
        for w in ("analytics", "applications")
        for r in read("stages-" + w)
        if int(r["strict"])
    ]


def original():
    from .ancestry import expand, population as old
    from .slice_inputs import compile_graphs
    from .variable_inputs import cases

    output = base / "reanalysis"
    output.mkdir(exist_ok=True, parents=True)
    subprocess.run(
        ["javac", "-proc:none", "-d", output, "runtime/VariableGraph.java"], check=True
    )
    todo = []
    for row in old():
        if row["origin"] == "blind":
            dest = expand(row, "reanalysis")
            if dest:
                todo.append(dest)
    compile_graphs(output, "reanalysis", todo, True)
    items = [r for r in cases() if (output / r["issue"] / "paths").exists()]
    assert len(items) == 197
    prepare(items, "reanalysis")


def prepare(items, variant="receiver"):
    output = base / "virtual"
    output.mkdir(exist_ok=True, parents=True)
    source = Path("runtime/VirtualEdges.java")
    subprocess.run(["javac", "-proc:none", "-d", output, source], check=True)
    todo = []
    for r in items:
        d = base / variant / r["issue"]
        if not (d / "paths").exists():
            raise FileNotFoundError(d)
        dest = d / "virtual.tsv"
        if (
            dest.exists()
            and dest.stat().st_mtime
            > max(source.stat().st_mtime, (d / "paths").stat().st_mtime)
            and b"\nD\t" in b"\n" + dest.read_bytes()[-32:]
        ):
            continue
        todo.append(d)
    for i in range(0, len(todo), 25):
        print(i, len(todo), todo[i].name, flush=True)
        subprocess.run(
            ["java", "-Xmx2048m", "-cp", output, "VirtualEdges", *todo[i : i + 25]],
            check=True,
        )


if __name__ == "__main__":
    if sys.argv[2] == "original":
        original()
        sys.exit()
    items = population()
    prepare(
        items[:313]
        if sys.argv[2] == "past"
        else items[313:]
        if sys.argv[2] == "new"
        else items
    )
