from functools import cache
import gzip, json, subprocess, sys
from pathlib import Path
from .data import root
from .report import by_key, read

base = root / "vars"


def cases():
    for row in read("stages-study"):
        if row["repo"] in ("flink", "zookeeper"):
            yield row


def artifact(row, name):
    return json.loads(
        gzip.decompress(
            (root / name / row["repo"] / (row["issue"] + ".gz")).read_bytes()
        )
    )


@cache
def predictions():
    return by_key("producer-study")


def files(d):
    def paths(keys):
        return list(dict.fromkeys(k.rsplit(":", 1)[0] for k in keys))

    blind = paths(d["anchors"][:6] + d["stack"][:10])
    ranked = paths(json.loads(predictions()[d["issue"]]["producers_top"]))
    return {
        "blind": blind,
        "ranked": sorted(set(blind + ranked)),
        "assisted": sorted(set(blind + paths(d["gold"]))),
    }


def run(mode):
    base.mkdir(exist_ok=True)
    subprocess.run(
        ["javac", "-proc:none", "-d", base, "runtime/VariableGraph.java"], check=True
    )
    pairs = {k: v for p in ("zookeeper", "flink") for k, v in by_key(p).items()}
    todo = []
    for row in cases():
        key = row["issue"]
        pair = pairs[key]
        paths = files(artifact(row, "remote"))
        names = paths[mode]
        if not names or (mode != "blind" and set(names) == set(paths["blind"])):
            continue
        dest = base / mode / key
        dest.mkdir(parents=True, exist_ok=True)
        for name in names:
            assert (
                ".." not in Path(name).parts
                and not Path(name).is_absolute()
                and name.endswith(".java")
            )
            src = dest / name
            if not src.exists():
                data = subprocess.check_output(
                    [
                        "git",
                        "-C",
                        root / (row["repo"] + ".git"),
                        "show",
                        pair["parent"] + ":" + name,
                    ]
                )
                src.parent.mkdir(parents=True, exist_ok=True)
                src.write_bytes(data)
        (dest / "paths").write_text("\n".join(names) + "\n")
        if (
            not (dest / "graph.tsv").exists()
            or (dest / "graph.tsv").stat().st_mtime
            < Path("runtime/VariableGraph.java").stat().st_mtime
            or not (dest / "graph.tsv").stat().st_size
            or not (dest / "graph.tsv")
            .read_bytes()
            .splitlines()[-1:][0]
            .startswith(b"D\t")
        ):
            todo.append(dest)
    print(mode, len(todo), flush=True)
    for i in range(0, len(todo), 25):
        subprocess.run(
            ["java", "-Xmx768m", "-cp", base, "VariableGraph", *todo[i : i + 25]],
            check=True,
        )
        print(mode, i + len(todo[i : i + 25]), flush=True)


if __name__ == "__main__":
    run(sys.argv[2])
