"""Joern graph of one starter bug: prepare the sources, then describe the export.

python graph.py sources <id> <checkout> <out>     copy the production Java files, the same set that was labelled
python graph.py stats <id> <export.dot> <out.json>
"""

import json
import re
import shutil
import sys
from pathlib import Path

import dataset

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scale"))


def sources(bug, src, out):
    from snapshot import production
    n = 0
    for f in Path(src).rglob("*.java"):
        rel = f.relative_to(src).as_posix()
        if production(rel) and f.is_file() and not f.is_symlink():
            (Path(out) / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(f, Path(out) / rel)
            n += 1
    print(bug["id"], "files", n)


def stats(bug, dot, out):
    methods, nodes, edges = [], 0, 0
    attr = re.compile(r'\b([A-Z_]+|label)="((?:\\.|[^"\\])*)"')
    with open(dot, encoding="utf-8", errors="replace") as h:
        for line in h:
            if "->" in line.split("[", 1)[0]:
                edges += 1
            elif line.lstrip().startswith('"'):
                nodes += 1
                if 'label="METHOD"' in line or "label=METHOD " in line:
                    a = dict(attr.findall(line))
                    if a.get("IS_EXTERNAL") != "true" and a.get("LINE_NUMBER"):
                        methods.append((a.get("FILENAME", ""), int(a["LINE_NUMBER"]), a.get("NAME", "")))
    cause = [{"method": t["id"], "in_graph": any(f.endswith(t["path"]) and t["start"] <= n <= t["end"] for f, n, _ in methods)} for t in bug["root_cause"]]
    result = {"id": bug["id"], "nodes": nodes, "edges": edges, "internal_methods": len(methods), "labelled_methods": bug["methods_total"],
              "dot_bytes": Path(dot).stat().st_size, "root_cause": cause}
    Path(out).write_text(json.dumps(result, indent=1) + "\n")
    print(json.dumps(result))


if __name__ == "__main__":
    command, key, *rest = sys.argv[1:]
    {"sources": sources, "stats": stats}[command](dataset.load()[key], *rest)
