"""Run only the synthetic fixtures below, comparing complete and missing source."""

import csv
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from worker import Worker

JAVA = ["java", "-XX:ActiveProcessorCount=1"]
CASES = ("simple", "other", "overload", "varargs", "hidden", "instance", "badarg")
STUB = "class Missing {}"


def program(case):
    typ = "String..." if case == "varargs" else "String"
    access = "" if case == "hidden" else "public"
    receiver = "new Example()" if case == "instance" else "Maker"
    static = "" if case == "instance" else "static"
    overload = (
        "public List<Integer> produce(int i){return List.of(7);}"
        if case == "overload"
        else ""
    )
    arg = "1" if case == "badarg" else "a"
    impl = "Other" if case == "other" else "Example"
    return f"""import java.util.*;
class Main {{
    static int mark;
    static int origin(){{return mark;}}
    static void error(int n){{System.out.println(n);}}
    static abstract class Maker<T> {{
        {static} Maker<String> get(Missing v){{return new {impl}();}}
        {access} abstract List<Integer> produce({typ} v);
        {overload}
    }}
    static class Example extends Maker<String> {{
        public List<Integer> produce({typ} v) {{List<Integer> a=new ArrayList<>();a.add(origin());return a;}}
    }}
    static class Other extends Maker<String> {{
        public List<Integer> produce({typ} v) {{List<Integer> a=new ArrayList<>();a.add(7);return a;}}
    }}
    static void entry(String a, Missing c){{List<Integer> result={receiver}.get(c).produce({arg});for(int n:result)error(n);}}
    public static void main(String[] args){{mark=Integer.parseInt(args[0]);entry("a",new Missing());}}
}}"""


def observe(code, case):
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)
        (path / "Main.java").write_text(code)
        (path / "Missing.java").write_text(STUB)
        compiled = subprocess.run(
            [
                *JAVA,
                "-m",
                "jdk.compiler/com.sun.tools.javac.Main",
                "-proc:none",
                "-XDrawDiagnostics",
                "Main.java",
                "Missing.java",
            ],
            check=False,
            cwd=path,
            capture_output=True,
            text=True,
        )
        if case == "badarg":
            assert (
                compiled.returncode == 1
                and "compiler.err.cant.apply.symbol" in compiled.stderr
            ), compiled.stderr
            return ("", "", "")
        assert compiled.returncode == 0, compiled.stderr
        values = [
            int(subprocess.check_output([*JAVA, "-cp", path, "Main", v], cwd=path))
            for v in ("0", "1")
        ]
        changed = int(values[0] != values[1])
        assert changed == int(case != "other")
        return (*values, changed)


def replay(worker, code, complete):
    rows = []
    files = {"Main.java": code.encode()}
    if complete:
        files["Missing.java"] = STUB.encode()
    (line,) = [
        i for i, s in enumerate(code.splitlines(), 1) if "static void entry(" in s
    ]
    info = worker.run(
        files,
        {"anchors": [f"Main.java:{line}-{line} entry"]},
        lambda path: True,
        rows.append,
        dump=True,
    )
    records = [r.decode().rstrip().split("\t") for r in rows]
    (origin,) = [r[1] for r in records if r[0] == "R" and r[2].endswith(" origin")]
    dist = {r[1]: int(r[-1]) for r in records if r[0] == "DIST"}
    return info, dist.get(origin, -1)


def probes():
    workers = {}
    try:
        for visitor, env in (
            ("original", "ORIGINAL_CLASSES"),
            ("chains", "CHAIN_CLASSES"),
        ):
            os.environ["WHOLE_CLASSES"] = os.environ[env]
            workers[visitor] = Worker(heap=768, cpus=1)
            workers[visitor].open()
        for case in CASES:
            code = program(case)
            a, b, changed = observe(code, case)
            for complete in (True, False):
                ref, old = replay(workers["original"], code, complete)
                info, new = replay(workers["chains"], code, complete)
                assert all(
                    ref[k] == info[k]
                    for k in (
                        "digest",
                        "methods",
                        "nodes",
                        "edges",
                        "parsed",
                        "diagnostics",
                    )
                )
                links = info.get("overlay_return", 0)
                assert links == int(not complete and case in {"simple", "other"}), case
                assert (old > 0) == (complete and case != "badarg")
                assert (new > 0) == (old > 0 or links == 1)
                yield {
                    "case": case,
                    "stub_present": int(complete),
                    "diagnostics": info["diagnostics"],
                    "output_0": a,
                    "output_1": b,
                    "changed": changed,
                    "original": old,
                    "chains": new,
                    "factory_edges": links,
                    "digest": ref["digest"],
                }
    finally:
        for worker in workers.values():
            worker.close()


if __name__ == "__main__":
    results = list(probes())
    writer = csv.DictWriter(
        sys.stdout, fieldnames=results[0].keys(), lineterminator="\n"
    )
    writer.writeheader()
    writer.writerows(results)
