from pathlib import Path
import subprocess
from collections import Counter
from .data import root
from .report import by_key, save
from .receiver_graph import augment, resolved, augmented, trace
from .variable_inputs import base
from .variables import Graph, effects

key = "ASTERIXDB-1481"
folder = base / "receiver" / key


def source(sha):
    def get(file):
        (name,) = [
            p
            for p in (folder / "paths").read_text().splitlines()
            if p.endswith("/" + file + ".java")
        ]
        return subprocess.check_output(
            ["git", "-C", root / "asterixdb.git", "show", sha + ":" + name], text=True
        ).splitlines(keepends=True)

    tree = get("TreeIndexNSMFrame")
    leaf = get("BTreeNSMLeafFrame")
    parts = {
        "HEADER": tree[36:45] + tree[92:103],
        "COPY": leaf[249:257],
        "GROWTH": leaf[304:328],
    }
    assert (
        "getLargeFlag()" in parts["COPY"][0] and "System.arraycopy" in parts["COPY"][-1]
    )
    assert "public void growCapacity" in parts["GROWTH"][
        0
    ] and "setLargeFlag(true)" in "".join(parts["GROWTH"])
    template = Path("runtime/PageProbe.java.in").read_text()
    for tag, lines in parts.items():
        template = template.replace("@" + tag + "@", "".join(lines))
    return template


def experiment():
    ref = by_key("seventh-pairs")[key]
    data = []
    for rev in ("parent", "fix"):
        dest = root / "page" / rev
        dest.mkdir(exist_ok=True, parents=True)
        java = dest / "PageProbe.java"
        java.write_text(source(ref[rev]))
        subprocess.run(["javac", "-proc:none", "-g", "-d", dest, java], check=True)
        runs = [
            subprocess.check_output(["java", "-cp", dest, "PageProbe"], text=True)
            for _ in range(3)
        ]
        assert runs[0] == runs[1] == runs[2]
        for line in runs[0].splitlines():
            page, delta, mode, initial, bits, left, before, right, result = line.split(
                "\t"
            )
            size, gap = int(page), int(delta)
            assert int(initial) == (3 if rev == "fix" or gap <= 0 else 1)
            assert int(bits) == {"natural": int(initial), "set": 3, "clear": 1}[mode]
            assert int(before) == size
            assert int(left) == size * (1 + max(0, (gap + size - 1) // size))
            assert int(right) == (int(left) if bits == "3" else size)
            assert (result == "ok") == (int(left) <= int(right))
            data.append(
                dict(
                    revision=rev,
                    sha=ref[rev],
                    page=page,
                    delta=delta,
                    mode=mode,
                    original_byte=initial,
                    byte=bits,
                    left=left,
                    before=before,
                    right=right,
                    result=result,
                )
            )
    assert len(data) == 90
    print(Counter((r["revision"], r["mode"], r["result"]) for r in data))
    save("page", data)


def paths():
    g = augment(Graph(folder))

    def point(line, name):
        (i,) = [
            n.id
            for n in g.nodes.values()
            if n.file.endswith("/BTreeNSMLeafFrame.java")
            and n.line == line
            and n.name == name
            and n.kind in ("call", "literal", "write")
        ]
        return i

    sink = point(257, "arraycopy")
    sources = [point(321, "buf"), point(308, "BOOLEAN_LITERAL")]
    records = []
    for mode, allowed in (
        ("base", effects),
        ("receiver", resolved),
        ("augmented", augmented),
    ):
        p = g.search([sink], allowed, True, 24)
        for i in sources:
            records.append(
                dict(
                    mode=mode,
                    source=g.nodes[i].line,
                    reached=int(i in p),
                    edges=len(p[i]) if i in p else "",
                    trace=trace(g, i, p[i]) if i in p else "",
                )
            )
    assert [r["edges"] for r in records] == ["", "", 4, "", 4, 17]
    save("page-paths", records)


if __name__ == "__main__":
    experiment()
    paths()
