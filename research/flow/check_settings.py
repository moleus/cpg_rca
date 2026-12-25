"""Limits of the two theorems of SOUNDNESS.md that are not a matter of one program text. Each part runs the program and then asks the graph.

body:  a new body writes a field that the old one did not touch: the method is in the graph of the changed program only
stack: the walk follows only the callers of the stack trace, although an earlier run of the same method wrote the value
roots: pruning starts at the method where the request enters, although the object was created before the request
exit:  System.exit ends the program before the log line
frame: the number in the name of an anonymous class, Main$2, is not the number that the compiler gives
"""

import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "scale")]

import flowfacts
import javafacts
import prune
from check_cases import owner
from check_prune import executed, record
from flowgraph import FlowGraph
from javafacts import M_END, M_NAME, M_START
from snapshot import Snapshot

SERVICE = """public class Main {
    static final Handler HANDLER = new Handler();

    public static void main(String[] args) {
        HANDLER.store = new Store();
        HANDLER.handle();
    }
}

class Handler {
    Store store;

    void handle() {
        store.read();
    }
}

class Store {
    void read() {
        Thread.yield();
    }
}
"""

EXIT = """public class Main {
    public static void main(String[] args) {
        guard();
        System.out.println("work");
    }

    static void guard() {
        if (closed()) {
            System.exit(0);
        }
    }

    static boolean closed() {
        return false;
    }
}
"""

ANONYMOUS = """public class Main {
    static class Inner {
        Runnable a = new Runnable() {
            public void run() {
            }
        };
    }

    static Runnable b = new Runnable() {
        public void run() {
        }
    };

    static Runnable c = new Runnable() {
        public void run() {
            StackTraceElement here = new Throwable().getStackTrace()[0];
            System.out.println(here.getClassName() + " " + here.getMethodName() + " " + here.getLineNumber());
        }
    };

    public static void main(String[] args) {
        c.run();
    }
}
"""

BODY = """public class Main {
    static String state = "a";

    public static void main(String[] args) {
        ping();
        System.out.println(state);
    }

    static void ping() {
    }
}
"""


def built(sources):
    snap = Snapshot([(p, javafacts.parse(s)) for p, s in sources.items()])
    snap.build(False)
    graph = FlowGraph(snap, [flowfacts.parse(s) for s in sources.values()])
    ids = {f"{snap.type_facts(snap.m_type[m])[0]}.{snap.m(m)[M_NAME]}": m for m in range(snap.n)}
    return snap, graph, ids


def stack():
    folder = HERE / "cases" / "391_method_called_twice"
    text = (folder / "Main.java").read_text()
    snap, graph, ids = built({"Main.java": text.encode()})
    lines = text.split("\n")
    at = lambda part: next(i for i, line in enumerate(lines, 1) if part in line)
    log = at("// LOG")
    start, cause = [(owner(snap, "Main.java", log), log, True, 0.0)], ids["Main.source"]
    free = cause in graph.slice(start)
    known = {ids["Main.work"]: (ids["Main.late"], at('work("z")'), "work"), ids["Main.late"]: (ids["Main.main"], at("late();"), "late")}
    bound = cause in graph.slice(start, known)
    print(f"stack: cause reached without a stack {free}, with the stack of the log line {bound}")
    return free, bound


def body(tmp):
    out, reached = [], []
    for name, text in (("old", BODY), ("new", BODY.replace("ping() {\n", 'ping() {\n        state = "b";\n'))):
        out.append(run(Path(tmp) / name, text))
        _, graph, ids = built({"Main.java": text.encode()})
        line = next(i for i, x in enumerate(text.split("\n"), 1) if "println" in x)
        reached.append(ids["Main.ping"] in graph.slice([(ids["Main.main"], line, True, 0.0)]))
    print(f"body: output {out[0]!r} becomes {out[1]!r}; Main.ping in the graph of the old program {reached[0]}, of the new program {reached[1]}")
    return out[0] != out[1], reached


def run(folder, text):
    folder.mkdir()
    (folder / "Main.java").write_text(text)
    return subprocess.run(["java", "-XX:TieredStopAtLevel=1", str(folder / "Main.java")], capture_output=True, text=True, timeout=110).stdout.strip()


def roots(tmp):
    folder = Path(tmp) / "program" / "service"
    folder.mkdir(parents=True)
    (folder / "Main.java").write_text(SERVICE)
    work = Path(tmp) / "work"
    work.mkdir()
    hits, status = record([folder], work)
    snap, graph, ids = built({"Main.java": SERVICE.encode()})
    ran = ids["Store.read"] in executed(snap, hits["service"])
    whole, request = ({ids["Store.read"]} <= prune.possible(graph, [ids[x]], set()) for x in ("Main.main", "Handler.handle"))
    print(f"roots: Store.read ran {ran} ({status['service']}); kept with the root main {whole}, with the root Handler.handle {request}")
    return ran, whole, request


def leave(tmp):
    out = [run(Path(tmp) / name, text) for name, text in (("open", EXIT), ("closed", EXIT.replace("return false", "return true")))]
    snap, graph, ids = built({"Main.java": EXIT.encode()})
    line = next(i for i, x in enumerate(EXIT.split("\n"), 1) if "println" in x)
    reached = ids["Main.closed"] in graph.slice([(ids["Main.main"], line, True, 0.0)])
    print(f"exit: output {out[0]!r} becomes {out[1]!r}; Main.closed reached {reached}")
    return out[0] != out[1], reached


def frame(tmp):
    text = run(Path(tmp) / "anonymous", ANONYMOUS).split()
    name, method, line = text[0], text[1], int(text[2])
    snap, _, _ = built({"Main.java": ANONYMOUS.encode()})
    m = snap.find_frame(name, method, line)
    first, last = snap.m(m)[M_START], snap.m(m)[M_END]
    print(f"frame: {name}.{method}:{line} is taken for the method in lines {first}-{last}, right {first <= line <= last}")
    return first <= line <= last


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        body(tmp), stack(), roots(tmp), leave(tmp), frame(tmp)
