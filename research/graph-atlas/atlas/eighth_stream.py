import gzip
import hashlib
import json
import subprocess
from collections import defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from .data import root
from .receiver_features import analyze
from .report import by_key, save
from .slice_inputs import compile_graphs, select
from .variable_inputs import artifact
from .virtual import columns
from .virtual_audit import inspect
from .virtual_inputs import population


def extract(archive, dest, key, inputs):
    for name, oid in inputs:
        if Path(name).is_absolute() or ".." in Path(name).parts or not name.endswith(".java"):
            raise ValueError(name)
        raw = archive.read(f"vars/receiver/{key}/{name}")
        blob = hashlib.sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest()
        if oid != blob:
            raise ValueError((key, name, oid, blob))
        source = dest / name
        source.parent.mkdir(parents=True, exist_ok=True)
        source.write_bytes(raw)
    (dest / "paths").write_text("".join(name + "\n" for name, _ in inputs))


def run():
    rows = by_key("eighth-pairs")
    frames = json.loads(Path("eighth-frames.json").read_text())
    inputs = defaultdict(list)
    for line in Path("eighth-files.tsv").read_text().splitlines():
        key, name, oid = line.split("\t")
        inputs[key].append((name, oid))
    strict = {r["issue"]: r for r in population()[313:]}
    assert rows.keys() == frames.keys() and len(rows) == 200
    assert len(strict) == 28 and strict.keys() <= inputs.keys() <= rows.keys()
    assert len(inputs) == 145 and sum(map(len, inputs.values())) == 2231
    diagnostics = {}
    root.mkdir(exist_ok=True, parents=True)
    with TemporaryDirectory(dir=root) as classes, ZipFile("eighth-parent.zip") as archive:
        subprocess.run(
            ["javac", "-proc:none", "-d", classes, "runtime/VariableGraph.java",
             "runtime/VirtualEdges.java"], check=True
        )
        for j, (key, r) in enumerate(rows.items(), 1):
            print(j, key, flush=True)
            desc = "\n".join(frames[key])
            metadata = artifact(r, "remote")
            seeds = select(metadata["anchors"], metadata["stack"], metadata["features"])
            assert bool(seeds) == (key in inputs), key
            with TemporaryDirectory(dir=root) as temp:
                dest = Path(temp)
                if seeds:
                    names = [name for name, _ in inputs[key]]
                    prior = artifact(r, "slices")
                    assert names[:len(seeds) - len(prior["dropped"])] == [
                        name for name in seeds if name not in prior["dropped"]
                    ], key
                    assert len(names) == len(set(names)) <= len(seeds) + 16
                    extract(archive, dest, key, inputs[key])
                    compile_graphs(classes, key, [dest], True)
                features = analyze(r, desc, dest)
                features["issue"] = key
                folder = root / "receivers" / r["repo"]
                folder.mkdir(exist_ok=True, parents=True)
                payload = json.dumps(features, separators=(",", ":")).encode()
                (folder / (key + ".gz")).write_bytes(gzip.compress(payload, mtime=0))
                if key in strict:
                    subprocess.run(
                        ["java", "-Xmx2048m", "-cp", classes, "VirtualEdges", dest],
                        check=True,
                    )
                    diagnostics[key] = inspect(strict[key], desc, "new", dest)
                    if key == "SQOOP-481":
                        columns(dest)
    assert diagnostics.keys() == strict.keys()
    save("virtual-new", [diagnostics[k][0] for k in strict])
    paths = [p for k in strict for p in diagnostics[k][1]]
    if paths:
        save("virtual-new-paths", paths)


if __name__ == "__main__":
    run()
