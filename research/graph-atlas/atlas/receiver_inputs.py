import sys
import subprocess
from .ancestry import expand
from .slice_inputs import population, compile_graphs
from .variable_inputs import base
from .report import by_key


def rows(group):
    if group == "eighth":
        return population(group)
    keys = by_key("through-seven")
    return population("training") + [
        r for r in population("test") if r["issue"] in keys
    ]


def main(group):
    output = base / "receiver"
    output.mkdir(exist_ok=True, parents=True)
    subprocess.run(
        ["javac", "-proc:none", "-d", output, "runtime/VariableGraph.java"], check=True
    )
    todo = []
    records = rows(group)
    assert (
        len(records)
        == len({r["issue"] for r in records})
        == (200 if group == "eighth" else 387)
    )
    for i, r in enumerate(records):
        folder = expand(dict(**r, origin="slice"), "receiver")
        if folder:
            todo.append(folder)
        if len(todo) >= 25 or i == len(records) - 1:
            print(i, r["issue"], flush=True)
            compile_graphs(output, group, todo, True)
            todo = []


if __name__ == "__main__":
    main(sys.argv[2])
