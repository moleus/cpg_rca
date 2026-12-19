import subprocess, shutil
from collections import defaultdict
from functools import lru_cache
from pathlib import Path
from .data import root
from .report import read
from .variable_inputs import cases, base
from .slice_inputs import compile_graphs
from .substance import parser, language, ts

query = ts.Query(
    language, "[(superclass) (super_interfaces) (extends_interfaces)] @relation"
)


@lru_cache(maxsize=6000)
def parents(raw):
    tree = parser.parse(raw)
    roots = []
    for node in ts.QueryCursor(query).captures(tree.root_node).get("relation", []):
        for n in node.named_children:
            for t in n.named_children if n.type == "type_list" else [n]:
                if t.type not in (
                    "type_identifier",
                    "generic_type",
                    "scoped_type_identifier",
                ):
                    continue
                roots.append(t.text.split(b"<")[0].decode(errors="replace").strip())
    imports = [
        n.text.decode(errors="replace").split()[-1].rstrip(";")
        for n in tree.root_node.named_children
        if n.type == "import_declaration"
    ]
    return sorted(set(roots)), imports


def population():
    refs = {
        r["issue"]: r
        for name in (
            "flink",
            "zookeeper",
            "reserve-pairs",
            "next-pairs",
            "fourth-pairs",
            "fifth-pairs",
            "sixth-pairs",
            "seventh-pairs",
        )
        for r in read(name)
    }
    for rows, origin in ((cases(), "blind"), (read("through-seven"), "slice")):
        for r in rows:
            k = r["issue"]
            yield dict(
                issue=k,
                repo=r["repo"],
                origin=origin,
                parent=refs[k]["parent"],
                fix=refs[k]["fix"],
            )


def source_files(row):
    folder = base / row["origin"] / row["issue"]
    return (
        (folder / "paths").read_text().splitlines()
        if (folder / "paths").exists()
        else []
    )


def resolve(name, path, imports, lookup):
    key = name.split(".")[-1] + ".java"
    options = lookup.get(key, [])
    explicit = [q for q in imports if q.endswith("." + name)]
    if "." in name or explicit:
        suffix = [q.replace(".", "/") + ".java" for q in (explicit or [name])]
        matches = [f for f in options if any(f.endswith("/" + s) for s in suffix)]
    else:
        nearby = str(Path(path).with_name(key))
        if nearby in options:
            return nearby
        suffix = [q[:-1].replace(".", "/") + key for q in imports if q.endswith(".*")]
        matches = [
            f for f in options if any(f.endswith("/" + s) for s in suffix)
        ] or options
    return matches[0] if len(matches) == 1 else None


def expand(row, variant="ancestors", *, ancestor_limit=16):
    from build import prod

    seeds = source_files(row)
    if not seeds:
        return
    dest = base / variant / row["issue"]
    old = base / row["origin"] / row["issue"]
    manifest = dest / "seeds"
    key = "\n".join([row["parent"], *seeds]) + "\n"
    if (
        manifest.exists()
        and manifest.read_text() == key
        and (dest / "graph.tsv").exists()
        and (dest / "graph.tsv").stat().st_mtime
        > max(
            Path(__file__).stat().st_mtime,
            Path("runtime/VariableGraph.java").stat().st_mtime,
        )
        and b"\nD\t" in (dest / "graph.tsv").read_bytes()[-32:]
    ):
        return

    def git(*args):
        return subprocess.check_output(
            ["git", "-C", root / (row["repo"] + ".git"), *args]
        )

    lookup = defaultdict(list)
    for name in (
        git("ls-tree", "--name-only", "-rz", row["parent"])
        .decode(errors="replace")
        .split("\0")
    ):
        if name.endswith(".java") and prod(name):
            lookup[name.rsplit("/", 1)[-1]].append(name)
    files = list(seeds)
    for name in files:
        assert not Path(name).is_absolute() and ".." not in Path(name).parts
        out = dest / name
        out.parent.mkdir(parents=True, exist_ok=True)
        if name in seeds:
            shutil.copyfile(old / name, out)
        elif not out.exists():
            out.write_bytes(git("show", row["parent"] + ":" + name))
        types, imports = parents(out.read_bytes())
        for s in types:
            p = resolve(s, name, imports, lookup)
            if p and p not in files and (
                ancestor_limit is None or len(files) < len(seeds) + ancestor_limit
            ):
                files.append(p)
    (dest / "paths").write_text("\n".join(files) + "\n")
    manifest.write_text(key)
    if variant != "ancestors" or files != seeds:
        return dest


def main():
    output = base / "ancestors"
    output.mkdir(exist_ok=True, parents=True)
    subprocess.run(
        ["javac", "-proc:none", "-d", output, "runtime/VariableGraph.java"], check=True
    )
    todo = []
    rows = list(population())
    assert len(rows) == len({r["issue"] for r in rows}) == 584
    for i, r in enumerate(rows):
        dest = expand(r)
        if dest:
            todo.append(dest)
        if len(todo) >= 25 or i == len(rows) - 1:
            print(i, r["issue"], flush=True)
            compile_graphs(output, "ancestry", todo)
            todo = []


if __name__ == "__main__":
    main()
