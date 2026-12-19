"""Small interventions using only locally authored sources. No project code runs."""

import io
import subprocess
import tempfile
from pathlib import Path

from score import save
from worker import Worker, modes

PRE = """public class Probe {
    static int mark, global;
    static int origin(){return mark;}
    static void error(int data){System.out.println(data);}
"""
POST = """
    public static void main(String[] args) {
        mark = Integer.parseInt(args[0]);
        new Probe().entry();
    }
}
"""

# Label how each authored snippet should respond to changing mark from 0 to 1.
CHECKS = [
    ("direct", "", "error(origin());", True),
    ("same_call", "static int id(int v){return v;}", "error(id(origin()));", True),
    (
        "other_call",
        "static int id(int v){return v;}",
        "int a=id(origin());int b=id(7);error(b);",
        False,
    ),
    (
        "ignored",
        "static int constant(int v){return 9;}",
        "error(constant(origin()));",
        False,
    ),
    ("local_reset", "", "int a=origin();a=3;error(a);", False),
    ("local_branch", "", "int a=origin();if(mark>1)a=3;error(a);", True),
    ("control", "", "if(origin()==1)error(1);else error(0);", True),
    ("control_same", "", "if(origin()==1)error(1);else error(1);", False),
    (
        "object",
        "static class Box {int x;}",
        "Box b=new Box();b.x=origin();error(b.x);",
        True,
    ),
    (
        "other_object",
        "static class Box {int x;}",
        "Box a=new Box(),b=new Box();a.x=origin();error(b.x);",
        False,
    ),
    (
        "read_before_write",
        "static class Box {int x;}",
        "Box b=new Box();error(b.x);b.x=origin();",
        False,
    ),
    ("static", "", "global=origin();error(global);", True),
    ("static_reset", "", "global=origin();global=8;error(global);", False),
    ("array_store", "", "int[] a={7};a[0]=origin();error(a[0]);", True),
    ("array_init", "", "int[] a={origin(),7};error(a[0]);", True),
    ("array_other", "", "int[] a={origin(),7};error(a[1]);", False),
    (
        "dispatch",
        "interface I{int fetch();} static class Impl implements I{public int fetch(){return origin();}}",
        "I i=new Impl();error(i.fetch());",
        True,
    ),
    (
        "concrete",
        "static class Impl{public int fetch(){return origin();}}",
        "Impl i=new Impl();error(i.fetch());",
        True,
    ),
    (
        "indirect_exception",
        "static void fail(int n){if(n==1)throw new IllegalArgumentException();}",
        "try{fail(origin());error(0);}catch(IllegalArgumentException ex){error(1);}",
        True,
    ),
    ("cancellation", "", "int a=origin();error(a-a);", False),
]


def inspect(worker, label, extension, statement, expected):
    body = PRE + "    " + extension + "\n    void entry(){" + statement + "}" + POST
    filename = "Probe.java"
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / filename).write_text(body)
        subprocess.run(
            [
                "java",
                "-m",
                "jdk.compiler/com.sun.tools.javac.Main",
                "-proc:none",
                "-classpath",
                tmp,
                filename,
            ],
            cwd=tmp,
            check=True,
            timeout=30,
        )
        logs = [
            subprocess.check_output(
                ["java", "-cp", tmp, "Probe", str(mark)], cwd=tmp, text=True, timeout=10
            ).strip()
            for mark in range(2)
        ]
        changed = logs[0] != logs[1]
        assert changed == expected and all(x.isdecimal() for x in logs), (label, logs)
    buf = io.BytesIO()
    meta = worker.run(
        {filename: body.encode()},
        {"anchors": ["Probe.java:6-6 entry"]},
        lambda p: True,
        buf.write,
        dump=True,
    )
    assert (
        meta["syntax"]
        == meta["diagnostics"]
        == meta["unvisitedSites"]
        == meta["capped"]
        == 0
    )
    assert meta["astRoots"] == meta["astNodes"] - meta["astEdges"] == 1
    assert meta["tagged"] == meta.get("edge_argument", 0) + meta.get("edge_return", 0)
    records = [l.split("\t") for l in buf.getvalue().decode().splitlines()]
    nodes = {r[1] for r in records if r[0] == "N"}
    parents = [r for r in records if r[0] == "A"]
    assert len(parents) == meta["astNodes"]
    assert all(0 <= int(r[2]) < int(r[1]) == i for i, r in enumerate(parents, 1))
    found = next(r for r in records if r[0] == "R" and r[2].endswith(" origin"))
    bal = next((r for r in records if r[0] == "B" and r[1] == found[1]), None)
    if bal:
        points = bal[3].split(",")
        assert len(points) == 1 + int(bal[2])
        assert all(p.split(":")[0] in nodes for p in points)
    attrs = {
        mode: int(found[10 + 2 * modes.index(mode)])
        for mode in ("values", "receiver", "bothcall")
    }
    depth = int(bal[2]) if bal else -1
    assert depth == -1 or 0 < attrs["receiver"] <= depth
    return dict(
        probe=label,
        observed_0=logs[0],
        observed_1=logs[1],
        changed=int(changed),
        **attrs,
        balanced=depth,
        rejected=meta.get("rejectedTransitions", 0),
        digest=meta["digest"],
    )


def check():
    w = Worker(heap=768, cpus=1, detail=True)
    try:
        table = [inspect(w, *t) for t in CHECKS]
    finally:
        w.close()
    by = {r["probe"]: r for r in table}
    assert by["same_call"]["balanced"] > 0
    assert by["other_call"]["receiver"] > 0 and by["other_call"]["balanced"] < 0
    return table


if __name__ == "__main__":
    table = check()
    save(Path("results/probes.csv"), table)
    for r in table:
        print(r["probe"], r["changed"], r["receiver"], r["balanced"])
