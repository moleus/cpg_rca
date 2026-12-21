"""Parse every parent. Header hashes are the only report input to the Java observer."""

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

from .throw_screen import cohort, read

cache = Path(os.environ["THROW_CACHE"])
classes = cache / "classes"


def build():
    classes.mkdir(exist_ok=True, parents=True)
    s = Path("whole/Whole.java").read_text()
    start = s.index("            task.analyze();")
    end = s.index('            g.totals.put("syntax"', start)
    s = s[:start] + "            new ThrowSites(g,lines).run(task,parsed);\n" + s[end:]
    start = s.index(
        "        for (int j=0;j<MODES.length;j++) {", s.index("    void output()")
    )
    end = s.index("        for (var e:totals.entrySet())", start)
    s = (
        s[:start]
        + """        for (int i=1;i<methods.size();i++) {
            Method m=methods.get(i);
            outStream.println("R\\t"+i+"\\t"+m.key+"\\t"+(m.production?1:0));
        }
"""
        + s[end:]
    )
    base = classes / "VariableGraph.java"
    base.write_text(
        Path("runtime/VariableGraph.java")
        .read_text()
        .replace("final class VariableGraph ", "class VariableGraph ")
    )
    path = classes / "Whole.java"
    path.write_text(s)
    subprocess.run(
        [
            "java",
            "-m",
            "jdk.compiler/com.sun.tools.javac.Main",
            "-proc:none",
            "-cp",
            classes,
            "-d",
            classes,
            base,
            path,
            *[
                Path("whole", n + ".java")
                for n in ("ThrowSites", "Extra", "Placebo", "Detail")
            ],
        ],
        check=True,
    )


def inspect(worker, files, prod, digests):
    sites = []
    order = hashlib.sha256()

    def collect(raw):
        if raw.startswith(b"R\t"):
            order.update(raw)
        elif raw.startswith(b"H\t"):
            _, m, line, digest, simple, resolved, kind, bound = (
                raw.decode().rstrip("\n").split("\t")
            )
            assert digest in digests and int(line) > 0
            sites.append(
                {
                    "id": m,
                    "line": line,
                    "digest": digest,
                    "simple": simple,
                    "resolved": resolved,
                    "kind": kind,
                    "constructor": bound,
                }
            )

    stats = worker.run(files, {"lines": sorted(set(digests))}, prod, collect)
    return {"order": order.hexdigest(), "sites": sites, "stats": stats}


def run():
    from . import ninth_graph as graph

    w = graph.wave
    folder = cache / w
    screen = {r["issue"]: r for r in read(folder / "screen.csv")}
    queries = cohort(w)
    assert screen.keys() == queries.keys()
    pins = graph.by_key(w + "-census")
    os.environ["WHOLE_CLASSES"] = str(classes)
    assert not os.getenv("JAVA_TOOL_OPTIONS")
    patch = set()
    if w == "fourteenth":
        patch = {
            r["issue"]
            for r in read(Path("whole/results/fourteenth/parser.csv"))
            if int(r["assertions"])
        }
    cls = hashlib.sha256(
        b"".join(p.read_bytes() for p in sorted(classes.glob("*.class")))
    ).hexdigest()
    for recovery in (False, True):
        parser = "stock"
        if recovery:
            if not patch:
                continue
            path = Path(os.environ["ALT_PARSER"])
            [fix] = path.rglob("*.class")
            parser = hashlib.sha256(fix.read_bytes()).hexdigest()
            os.environ["JAVA_TOOL_OPTIONS"] = "--patch-module=jdk.compiler=" + str(
                path.resolve()
            )
        worker = graph.Worker(heap=2900, cpus=1)
        try:
            for k, headers in queries.items():
                if (k in patch) != recovery:
                    continue
                meta = screen[k]
                stamp = hashlib.sha256(
                    json.dumps([cls, parser, meta, headers], sort_keys=True).encode()
                ).hexdigest()
                target = folder / (k + ".json")
                if not target.exists():
                    files = graph.sources(pins[k])
                    assert sum(map(len, files.values())) == int(meta["size"])
                    obj = inspect(
                        worker,
                        files,
                        graph.production_for(w, graph.prod),
                        [h for _, _, h in headers],
                    )
                    del files
                    obj.update(stamp=stamp, classes=cls, parser=parser)
                    tmp = target.with_suffix(".writing")
                    tmp.write_text(json.dumps(obj, sort_keys=True))
                    tmp.replace(target)
                obj = json.loads(target.read_bytes())
                assert obj["stamp"] == stamp and obj["stats"]["parsed"] == int(
                    meta["files"]
                )
                print(
                    w, k, obj["stats"].get("literal", 0), len(obj["sites"]), flush=True
                )
        finally:
            worker.close()
            os.environ.pop("JAVA_TOOL_OPTIONS", None)


if __name__ == "__main__":
    if sys.argv[1] == "build":
        build()
    else:
        run()
