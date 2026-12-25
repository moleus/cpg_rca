"""Which methods of a project class can a library call? Three proposed rules, tested by running a library whose source the graph does not see.

(a) not a private method without an annotation, except a setter with one parameter, a method whose name is a string of the project, and the hooks of serialization
(b) a package-private method without an annotation only when an unresolved superclass is outside java.* and javax.*, or can be in the package of the class
(c) the hooks of serialization run only behind a stream, a name with "serializ", a listed class of the JDK, or a library outside the JDK that gets a serializable
object (writing only)

usage: check_library_rules.py [FOLDER WITH JACKSON JARS]
"""

import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "scale")]

import flowfacts
import javafacts
import prune
from flowgraph import FlowGraph
from javafacts import M_NAME
from snapshot import Snapshot

BASE = "package p;\npublic class Base {\n    void hook() {\n        System.out.println(\"Base.hook\");\n    }\n    public static void go(Base b) {\n        b.hook();\n    }\n}\n"
MIDDLE = "package q;\npublic class Middle extends p.Base {\n}\n"
CALLER = "package lib;\npublic class Caller {\n    public static void call(Object o, String name) throws Exception {\n        var m = o.getClass().getDeclaredMethod(name);\n" \
         "        m.setAccessible(true);\n        m.invoke(o);\n    }\n}\n"
TOOL = "package p;\npublic class Tool {\n    public static void go(Child c) {\n        c.hook();\n    }\n}\n"


def child(package, parent, modifier, call, extra=""):
    return f"""package {package};

public class Child {parent} {{
    {modifier}void hook() {{
        System.out.println("Child.hook");
    }}
{extra}
    public static void main(String[] args) throws Exception {{
        {call};
    }}
}}
"""


JACKSON = """package p;

import com.fasterxml.jackson.databind.ObjectMapper;

public class Child implements java.io.Serializable {
    private String name;

    private void setName(String name) {
        System.out.println("Child.hook");
        this.name = name;
    }

    public static void main(String[] args) throws Exception {
        new ObjectMapper().readValue("{\\"name\\": \\"x\\"}", Child.class);
    }
}
"""

SCALAR = """package p;

import com.fasterxml.jackson.databind.ObjectMapper;

public class Child implements java.io.Serializable {
    private Child(String text) {
        System.out.println("Child.hook");
    }

    public static void main(String[] args) throws Exception {
        new ObjectMapper().readValue("\\"x\\"", Child.class);
    }
}
"""

DEFAULT = """package p;

import com.fasterxml.jackson.databind.ObjectMapper;

public class Child implements java.io.Serializable {
    private Child() {
        System.out.println("Child.hook");
    }

    public static void main(String[] args) throws Exception {
        new ObjectMapper().readValue("{}", Child.class);
    }
}
"""

GETTER = """package p;

import com.fasterxml.jackson.databind.ObjectMapper;

public class Child implements java.io.Serializable {
    public String word = "x";

    private String getName() {
        System.out.println("Child.hook");
        return "y";
    }

    public static void main(String[] args) throws Exception {
        new ObjectMapper().writeValueAsString(new Child());
    }
}
"""

CACHE = """package lib;

import java.io.*;

public class Cache {
    public Object held;

    public static Cache main() {
        return new Cache();
    }

    public void put(Object o) throws IOException {
        new ObjectOutputStream(OutputStream.nullOutputStream()).writeObject(o);
    }

    public void flush() throws IOException {
        put(held);
    }
}
"""


def item(call):
    return f"""package p;

import java.io.*;
import java.util.*;

public class Child implements Serializable {{
    private void writeObject(ObjectOutputStream out) {{
        System.out.println("Child.hook");
    }}

    public static void main(String[] args) throws Exception {{
        {call}
    }}
}}
"""


# name, library sources, project source, the tested method, what the rule of the proposal says: can the library call it
TESTS = [
    ("a: private method with the name of a library method, other package", {"p/Base.java": BASE}, child("r", "extends p.Base", "private ", "p.Base.go(new Child())"), "hook", False),
    ("a: private method, its name is given to the library as a string", {"lib/Caller.java": CALLER}, child("p", "implements Runnable", "private ", 'lib.Caller.call(new Child(), "hook")',
     "    public void run() {\n    }\n"), "hook", False),
    ("a: private setter found by Jackson, the name comes from the data", None, JACKSON, "setName", True),
    ("a: private constructor with one argument, called by Jackson", None, SCALAR, "<init>", True),
    ("a: private constructor without arguments, called by Jackson", None, DEFAULT, "<init>", True),
    ("a: private getter, Jackson takes only public ones", None, GETTER, "getName", False),
    ("a: private setter with a small letter, called by Jackson", None, JACKSON.replace("setName", "setname"), "setname", True),
    ("a: public setter of a class without a library parent, called by Jackson", None, JACKSON.replace(" implements java.io.Serializable", "").replace("private void", "public void"),
     "setName", True),
    ("b: library parent of the same package named like a class of java.lang", {"p/Record.java": BASE.replace("Base", "Record")},
     child("p", "extends Record", "", "p.Record.go(new Child())"), "hook", True),
    ("c: the library gets the object", {"lib/Cache.java": CACHE}, item("lib.Cache c = lib.Cache.main(); c.put(new Child());"), "writeObject", True),
    ("c: the receiver is the result of a library call", {"lib/Cache.java": CACHE}, item("lib.Cache.main().put(new Child());"), "writeObject", True),
    ("c: the library gets a list of objects", {"lib/Cache.java": CACHE}, item("lib.Cache c = lib.Cache.main(); c.put(new ArrayList<Child>(List.of(new Child())));"), "writeObject", True),
    ("c: the object is put into a field of the library object", {"lib/Cache.java": CACHE}, item("lib.Cache c = lib.Cache.main(); c.held = new Child(); c.flush();"), "writeObject", True),
    ("b: supertype in the same package", {"p/Base.java": BASE}, child("p", "extends Base", "", "Base.go(new Child())"), "hook", True),
    ("b: supertype in another package", {"p/Base.java": BASE}, child("r", "extends p.Base", "", "p.Base.go(new Child())"), "hook", False),
    ("b: supertype in another package, its own parent in the same one", {"p/Base.java": BASE, "q/Middle.java": MIDDLE}, child("p", "extends q.Middle", "", "Base.go(new Child())"), "hook", True),
    ("b: no supertype, another module has a class in the same package", {"p/Tool.java": TOOL}, child("p", "implements Runnable", "", "Tool.go(new Child())",
     "    public void run() {\n    }\n"), "hook", False),
]


def test(name, library, project, method, allowed, jars):
    if library is None and not jars:
        return print(f"{name}: NOT RUN, no jars")
    with tempfile.TemporaryDirectory() as tmp:
        for path, text in {**(library or {}), **{f"{re.search(r'package (.+);', project)[1]}/Child.java": project}}.items():
            (Path(tmp) / path).parent.mkdir(parents=True, exist_ok=True)
            (Path(tmp) / path).write_text(text)
        path = ":".join([tmp, *jars])
        built = subprocess.run(["javac", "-nowarn", "-cp", path, "-d", tmp, *map(str, Path(tmp).rglob("*.java"))], capture_output=True, text=True, timeout=110)
        main = re.search(r"package (.+);", project)[1] + ".Child"
        done = subprocess.run(["java", "-XX:TieredStopAtLevel=1", "-cp", path, main], capture_output=True, text=True, timeout=110)
    ran = "Child.hook" in done.stdout
    data = project.encode()
    snap = Snapshot([("Child.java", javafacts.parse(data))])
    snap.build(False)
    graph = FlowGraph(snap, [flowfacts.parse(data)])
    m = next(m for m in range(snap.n) if snap.m(m)[M_NAME] == method)
    held = [x for x, ms in (("entries", graph.entries(snap.m_type[m])), ("invocable", graph.invocable)) if m in ms]
    root = next(m for m in range(snap.n) if snap.m(m)[M_NAME] == "main")
    held += ["prune.possible"] if m in prune.possible(graph, [root], set()) else []
    error = (built.stderr + done.stderr).strip()[-300:]
    print(f"{name}: ran {ran}, the rule allows it {allowed}{'  <- RULE REFUTED' if ran and not allowed else ''}{'  <- LOST' if ran and 'prune.possible' not in held else ''}; the graph has it in {held}"
          + (f"; ERROR {error}" if error else ""))


def main():
    jars = [str(x) for x in Path(sys.argv[1]).glob("*.jar")] if len(sys.argv) > 1 else []
    for x in TESTS:
        test(*x, jars)


if __name__ == "__main__":
    main()
