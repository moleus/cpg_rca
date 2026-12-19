import sys, subprocess, re
from pathlib import Path
from .report import read
from .data import root
from .variable_inputs import base, artifact


def select(anchors, stack, features):
    def names(keys):
        return list(dict.fromkeys(k.rsplit(":", 1)[0] for k in keys))

    roots = names(anchors[:6] + stack[:10])
    if not roots:
        return []
    score = {
        k: max(v[16], v[31])
        for k, v in features.items()
        if not (v[3] or v[4]) and max(v[16], v[31]) > 0.001
    }
    ranked = names(sorted(score, key=lambda k: (-score[k], k)))
    return roots + [p for p in ranked if p not in roots][:5]


def population(group):
    if group == "eighth":
        return read("eighth-pairs")
    if group == "test":
        return read("seventh-pairs")
    keys = {r["issue"] for r in read("through-six")} | {
        r["issue"]
        for r in read("raw-frames")
        if not int(r["frame_method"])
        and r["repo"] in ("flink", "zookeeper", "storm", "accumulo")
    }
    refs = [r | {"repo": p} for p in ("flink", "zookeeper") for r in read(p)] + [
        r
        for ds in "external reserve next fourth fifth sixth".split()
        for r in read(ds + "-pairs")
    ]
    data = [r for r in refs if r["issue"] in keys]
    assert len(data) == len(keys) == 329, (len(data), len(keys))
    return data


def prepare(group, rows=None):
    output = base / "slice"
    output.mkdir(exist_ok=True, parents=True)
    subprocess.run(
        ["javac", "-proc:none", "-d", output, "runtime/VariableGraph.java"], check=True
    )
    if rows is None:
        rows = population(group)
    todo = []
    for row in rows:
        key = row["issue"]
        d = artifact(row, "remote")
        files = select(d["anchors"], d["stack"], d["features"])
        if not files:
            continue
        dest = output / key
        dest.mkdir(exist_ok=True)
        for name in files:
            assert (
                ".." not in Path(name).parts
                and not Path(name).is_absolute()
                and name.endswith(".java")
            )
            src = dest / name
            if not src.exists():
                raw = subprocess.check_output(
                    [
                        "git",
                        "-C",
                        root / (row["repo"] + ".git"),
                        "show",
                        row["parent"] + ":" + name,
                    ]
                )
                src.parent.mkdir(parents=True, exist_ok=True)
                src.write_bytes(raw)
        manifest = "\n".join(files) + "\n"
        graph = dest / "graph.tsv"
        if (
            graph.exists()
            and (dest / "paths").read_text() == manifest
            and graph.stat().st_mtime
            > Path("runtime/VariableGraph.java").stat().st_mtime
            and b"\nD\t" in graph.read_bytes()[-32:]
        ):
            continue
        (dest / "paths").write_text(manifest)
        todo.append(dest)
    print(group, len(rows), len(todo), flush=True)

    compile_graphs(output, group, todo)


def compile_graphs(output, group, todo, receivers=False):
    def batch(paths, retry=True):
        large = any(
            sum(
                (folder / f).stat().st_size
                for f in (folder / "paths").read_text().splitlines()
            )
            > 4 * 1024**2
            for folder in paths
        )
        result = subprocess.run(
            [
                "java",
                "-Xmx2560m" if large else "-Xmx768m",
                "-Datlas.receivers=" + str(receivers).lower(),
                "-cp",
                output,
                "VariableGraph",
                *paths,
            ],
            capture_output=True,
            text=True,
        )
        if result.returncode == 0:
            return
        # Incomplete supertype chains can crash JDK 21 during attribution.
        # Retry only this exact failure on the legacy receiver projection.
        # The independent whole-project compiler already reads every file.
        if (
            retry
            and group == "eleventh"
            and receivers
            and "java.lang.NullPointerException" in result.stderr
            and "getTypeArguments()" in result.stderr
            and "Types.sideCast" in result.stderr
        ):
            if len(paths) > 1:
                mid = len(paths) // 2
                batch(paths[:mid])
                batch(paths[mid:])
                return
            from .ancestry import expand
            from .report import by_key

            folder = paths[0]
            row = by_key(group + "-pairs")[folder.name]
            previous = (folder / "paths").read_text().splitlines()
            same = expand(dict(row, origin="slice"), "receiver", ancestor_limit=None)
            current = (folder / "paths").read_text().splitlines()
            assert same == folder and current[: len(previous)] == previous
            if len(current) == len(previous):
                raise RuntimeError(result.stderr[:1800])
            print("javac sideCast", folder.name, len(previous), len(current), flush=True)
            batch(paths, False)
            return
        if (
            not retry
            or "visitYield" not in result.stderr
            or "java.lang.AssertionError" not in result.stderr
        ):
            raise RuntimeError(result.stderr[:1800])
        if len(paths) > 1:
            mid = len(paths) // 2
            batch(paths[:mid])
            batch(paths[mid:])
            return
        folder = paths[0]
        names = (folder / "paths").read_text().splitlines()
        drop = [
            f
            for f in names
            if re.search(rb"\breturn\s+switch\s*\(", (folder / f).read_bytes())
        ]
        if len(drop) != 1 or len(names) == 1:
            raise RuntimeError(result.stderr[:1500])
        print("javac visitYield", folder.name, drop, flush=True)
        (folder / "paths").write_text(
            "\n".join(f for f in names if f not in drop) + "\n"
        )
        batch(paths, False)

    for i in range(0, len(todo), 25):
        batch(todo[i : i + 25])
        print(group, i + len(todo[i : i + 25]), flush=True)


if __name__ == "__main__":
    prepare(sys.argv[2])
