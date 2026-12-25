#!/usr/bin/env python3
"""One small program for every argument of every public method of common JDK classes: does the graph know what the library does with it?

calls.py OUT.jsonl [part=I/N]
called: the library runs equals, hashCode, compareTo or toString of a project object: pruning has to keep the method, and the slice has to have it if it changes the result.
kept: the argument changes what the receiver holds.   given: the argument changes the result.   read: the content of the receiver changes the result.
The truth is a run, as for the random programs. The marked value comes from the method Main.mark, so the question is whether the slice has this method."""

import itertools
import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import fuzz  # noqa: E402

LIST, MAP = "new %s<>(List.of(M, 2, 3, 4))", 'new %s<>(Map.of("a", M, "b", 2))'
MADE = {                                                   # class -> (type of the variable, statements that make it with the value M, how to print it)
    **{c: ("%s<Integer>" % c, LIST % c, "x") for c in "ArrayList LinkedList Vector ArrayDeque HashSet LinkedHashSet TreeSet PriorityQueue CopyOnWriteArrayList LinkedBlockingDeque ConcurrentLinkedQueue".split()},
    "List": ("List<Integer>", LIST % "ArrayList", "x"), "Deque": ("Deque<Integer>", LIST % "ArrayDeque", "x"), "Stack": ("Stack<Integer>", "new Stack<>(); x.addAll(List.of(M, 2, 3, 4))", "x"),
    **{c: ("%s<String, Integer>" % c, MAP % c, "x") for c in "HashMap LinkedHashMap TreeMap Hashtable ConcurrentHashMap ConcurrentSkipListMap".split()},
    "Map": ("Map<String, Integer>", MAP % "HashMap", "x"), "Properties": ("Properties", 'new Properties(); x.setProperty("a", "k" + M)', "x"), "BitSet": ("BitSet", "new BitSet(); x.set(M)", "x"),
    "StringJoiner": ("StringJoiner", 'new StringJoiner(","); x.add("k" + M)', "x"), "AtomicInteger": ("AtomicInteger", "new AtomicInteger(M)", "x"), "AtomicLong": ("AtomicLong", "new AtomicLong(M)", "x"),
    "AtomicBoolean": ("AtomicBoolean", "new AtomicBoolean(M > 1)", "x"), "AtomicReference": ("AtomicReference<Integer>", "new AtomicReference<>(M)", "x"),
    "AtomicIntegerArray": ("AtomicIntegerArray", "new AtomicIntegerArray(new int[] {M, 2, 3})", "x"), "LongAdder": ("LongAdder", "new LongAdder(); x.add(M)", "x"),
    "CompletableFuture": ("CompletableFuture<Integer>", "new CompletableFuture<>()", "x.getNow(0)"), "StringBuilder": ("StringBuilder", 'new StringBuilder("abcd" + M)', "x"),
    "StringBuffer": ("StringBuffer", 'new StringBuffer("abcd" + M)', "x"), "StringWriter": ("StringWriter", 'new StringWriter(); x.write("k" + M)', "x"),
    "ByteArrayOutputStream": ("ByteArrayOutputStream", "new ByteArrayOutputStream(); x.write(60 + M)", "x"), "Date": ("Date", "new Date(M)", "x.getTime()"),
    "ThreadLocal": ("ThreadLocal<Integer>", "ThreadLocal.withInitial(() -> M)", "x.get()"), "IntBuffer": ("IntBuffer", "IntBuffer.wrap(new int[] {M, 2, 3, 4})", "Arrays.toString(x.array())"),
    "ByteBuffer": ("ByteBuffer", "ByteBuffer.wrap(new byte[] {(byte) M, 2, 3, 4, 5, 6, 7, 8, 9})", "Arrays.toString(x.array())"),
}
ARRAY = {"int": "new int[] {M, 2, 3, 4}", "long": "new long[] {M, 2, 3, 4}", "char": "new char[] {(char) (96 + M), 'b', 'c', 'd'}", "byte": "new byte[] {(byte) M, 2, 3, 4}", "short": "new short[] {(short) M, 2, 3, 4}",
         "double": "new double[] {M, 2, 3, 4}", "float": "new float[] {M, 2, 3, 4}", "boolean": "new boolean[] {M > 1, true, false, true}", "Integer": "new Integer[] {M, 2, 3, 4}",
         "Object": "new Object[] {M, 2, 3, 4}", "String": 'new String[] {"k" + M, "b"}'}
VALUE = {"int": "M", "long": "M", "double": "M", "float": "M", "short": "(short) M", "byte": "(byte) M", "char": "(char) (96 + M)", "boolean": "M > 1", "Integer": "M", "Object": "M", "String": '"k" + M', "CharSequence": '"k" + M',
         "Date": "new Date(M)", "StringBuffer": 'new StringBuffer("k" + M)', "Throwable": 'new IllegalStateException("k" + M)', "TimeUnit": "TimeUnit.SECONDS", "Executor": "Runnable::run", "Runnable": "() -> { }",
         "BitSet": "BitSet.valueOf(new long[] {M})", "StringJoiner": 'new StringJoiner(",").add("k" + M)'}
RESULT = {"Integer": "M", "Object": "M", "String": '"k" + M', "CompletionStage": "CompletableFuture.completedFuture(M)"}


def value(ty, mark, key=False):
    """key: a key of a map. An expression of the type with the text of `mark` inside, None when no expression is known."""
    if not re.fullmatch(r"[\w\[\]]+(<.*>)?", ty):
        return None
    head, args = re.match(r"([\w\[\]]+)(?:<(.*)>)?$", ty).groups()
    args = re.findall(r"\w+(?:<[^<>]*>)?", args or "")
    if key and ty in ("String", "Object"):
        out = '(M > 1 ? "b" : "a")'
    elif ty == "IntFunction<Integer[]>":
        out = "Integer[]::new"
    elif ty.endswith("[]"):
        out = ARRAY.get(ty[:-2])
    elif head in VALUE:
        out = VALUE[head]
    elif head in ("Collection", "List", "Set", "SortedSet", "NavigableSet"):
        out = {"SortedSet": "new TreeSet<>(%s)", "NavigableSet": "new TreeSet<>(%s)", "Set": "new HashSet<>(%s)"}.get(head, "new ArrayList<>(%s)") % "List.of(M, 7)"
    elif head in ("Map", "SortedMap", "NavigableMap"):
        out = {"Map": "%s"}.get(head, "new TreeMap<>(%s)") % 'Map.of("k" + M, M)'
    elif head == "CompletionStage":
        out = "CompletableFuture.completedFuture(M)"
    elif head in ("Consumer", "BiConsumer"):
        out = "p -> { }" if head == "Consumer" else "(p, q) -> { }"
    elif head == "Comparator":
        out = "(p, q) -> M > 1 ? 1 : -1"
    elif re.search(r"Function|Operator|Supplier|Predicate", head):
        n = 0 if "Supplier" in head else 2 if head.startswith(("Bi", "ToIntBi", "ToLongBi", "ToDoubleBi")) or "BinaryOperator" in head else 1
        give = "M > 1" if "Predicate" in head else RESULT.get((args[-1] if args else "Integer").split("<")[0], "M") if head in ("Function", "BiFunction", "Supplier", "UnaryOperator", "BinaryOperator") else "M"
        out = ("()", "p", "(p, q)")[n] + " -> " + give
    else:
        out = None
    return out and re.sub(r"\bM\b", mark, out)


def program(lines):
    body = "\n".join("        " + x for x in lines)
    return {"app/Main.java": """package app;

import java.io.*;
import java.nio.*;
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;
import java.util.function.*;

public class Main {
    public static void main(String[] args) throws Exception { zz.P.enter(1);
%s
    }
    static int mark() { zz.P.enter(2);
        return zz.P.i(3, 1);
    }
}
""" % body}


ITEM = """    static class Item implements Comparable<Item> {
        final int n;
        Item(int n) { zz.P.enter(10);
            this.n = zz.P.i(11, n);
        }
        public boolean equals(Object other) { zz.P.enter(12);
            return zz.P.z(13, other instanceof Item one && one.n == n);
        }
        public int hashCode() { zz.P.enter(14);
            return zz.P.i(15, n);
        }
        public int compareTo(Item other) { zz.P.enter(16);
            return zz.P.i(17, Integer.compare(n, other.n));
        }
        public String toString() { zz.P.enter(18);
            return zz.P.s(19, "i" + n);
        }
    }
"""
OF_ITEMS = """java.util.ArrayList java.util.LinkedList java.util.Vector java.util.ArrayDeque java.util.HashSet java.util.LinkedHashSet java.util.TreeSet java.util.PriorityQueue java.util.HashMap java.util.LinkedHashMap
java.util.TreeMap java.util.Hashtable java.util.concurrent.ConcurrentHashMap java.util.concurrent.CopyOnWriteArrayList java.util.concurrent.LinkedBlockingDeque java.util.concurrent.ConcurrentSkipListMap
java.util.concurrent.atomic.AtomicReference java.lang.StringBuilder java.lang.StringBuffer java.util.List java.util.Map java.util.Deque java.util.stream.Stream java.util.Optional java.io.PrintStream
java.util.concurrent.CompletableFuture static:java.util.Collections static:java.util.Arrays static:java.util.Objects static:java.lang.String static:java.text.MessageFormat static:java.lang.System static:java.util.List
static:java.util.Set static:java.util.Map""".split()


def called():
    """The same calls with objects of a project class instead of numbers and texts."""
    items = {"Item": "new Item(M)", "Object": "new Item(M)", "Item[]": "new Item[] {new Item(M), new Item(2), new Item(3)}", "Object[]": "new Item[] {new Item(M), new Item(2), new Item(3)}",
             "IntFunction<Item[]>": "Item[]::new"}
    made = {**{c: ("%s<Item>" % c, "new %s<>(List.of(new Item(1), new Item(2), new Item(3)))" % c) for c, v in MADE.items() if v[1] == LIST % c}, "List": ("List<Item>", "new ArrayList<>(List.of(new Item(1), new Item(2)))"),
            "Deque": ("Deque<Item>", "new ArrayDeque<>(List.of(new Item(1), new Item(2)))"), **{c: ("%s<Item, Item>" % c, "new %s<>(Map.of(new Item(1), new Item(5)))" % c) for c, v in MADE.items() if v[1] == MAP % c},
            "Map": ("Map<Item, Item>", "new HashMap<>(Map.of(new Item(1), new Item(5)))"), "AtomicReference": ("AtomicReference<Item>", "new AtomicReference<>(new Item(1))"),
            "StringBuilder": ("StringBuilder", 'new StringBuilder("abcd")'), "StringBuffer": ("StringBuffer", 'new StringBuffer("abcd")'), "Stream": ("Stream<Item>", "Stream.of(new Item(3), new Item(2), new Item(2))"),
            "Optional": ("Optional<Item>", "Optional.of(new Item(1))"), "PrintStream": ("PrintStream", "new PrintStream(new ByteArrayOutputStream())"),
            "CompletableFuture": ("CompletableFuture<Item>", "CompletableFuture.completedFuture(new Item(1))")}

    def give(p):
        if p in items:
            return items[p].replace("M", "1")
        if re.match(r"((Bi)?Function|(Unary|Binary)Operator|Supplier)<", p) and re.search(r"[<,]Item>+$", p):
            return re.sub(r"-> .*", "-> new Item(4)" if not p.endswith(">>") else "-> CompletableFuture.completedFuture(new Item(4))" if "CompletionStage" in p else "-> null", value(p, "1") or "") or None
        if p.startswith("Map<"):
            return "Map.of(new Item(1), new Item(6))"
        if re.match(r"(Collection|List|Set|Iterable)<", p) or re.match(r"(Sorted|Navigable)Set<", p):
            return ("new TreeSet<>(%s)" if p[0] in "SN" and p[:3] != "Set" else "new HashSet<>(%s)" if p[:3] == "Set" else "new ArrayList<>(%s)") % "List.of(new Item(1), new Item(7))"
        return value(p, "1")
    rows = subprocess.run(["java", "-DK=Item", "-DV=Item", str(HERE / "Methods.java")] + OF_ITEMS, capture_output=True, text=True, check=True).stdout.rstrip("\n").split("\n")
    for row in sorted(set(rows)):
        cls, name, params, result = row.split("\t")
        static, cls = cls.startswith("static:"), cls.replace("static:", "")
        params = [p for p in re.findall(r"(?:[^;<]|<(?:[^<>]|<[^<>]*>)*>)+", params)]
        given = [give(p) for p in params]
        if None in given or name in SKIP:
            continue
        lines = [] if static else ["%s x = %s;" % made[cls]]
        call = "%s.%s(%s)" % (cls if static else "x", name, ", ".join(given))
        text = 'System.out.println("r=" + %s); // LOG'
        if result in ("int", "long", "boolean", "String"):
            lines.append(text % call)
        elif result == "Item":
            lines.append(text % (call + ".n"))
        else:
            if result == "Stream":
                call += ".count()" if name != "sorted" else ".toList()"
            lines += [call + ";", 'System.out.println("r=" + %s); // LOG' % ("x.size()" if not static and re.search(r"(List|Map|Set|Deque|Queue|Vector)$", cls) else "5")]
        files = program(lines)
        files["app/Main.java"] = files["app/Main.java"].replace("    static int mark()", ITEM + "    static int mark()").replace("import java.util.function.*;", "import java.util.function.*;\nimport java.util.stream.*;\nimport java.text.*;")
        yield "called", "%s.%s(%s)" % (cls, name, ", ".join(params)), -1, -1, files


SKIP = ("wait", "exit", "halt", "runFinalization", "gc", "load", "loadLibrary", "setOut", "setErr", "setIn", "console", "nanoTime", "currentTimeMillis", "getAsync", "obtrudeException", "completeExceptionally")


def shown(ty, e):
    if ty.endswith("[]"):
        return "Arrays.toString(%s)" % e
    return e + {"Iterator": ".next()", "ListIterator": ".next()", "Enumeration": ".nextElement()", "Stream": ".toList()", "IntStream": ".sum()", "CompletableFuture": ".getNow(0)"}.get(ty, "")


def programs():
    rows = subprocess.run(["java", str(HERE / "Methods.java")] + CLASSES, capture_output=True, text=True, check=True).stdout.rstrip("\n").split("\n")
    line = lambda e: 'System.out.println("r=" + (%s)); // LOG' % e
    for row in sorted(set(rows)):
        cls, name, params, result = row.split("\t")
        static, cls = cls.startswith("static:"), cls.replace("static:", "")
        params = [p for p in re.findall(r"(?:[^;<]|<(?:[^<>]|<[^<>]*>)*>)+", params)]
        keyed = lambda k: k == 0 and "Map<" in MADE.get(cls, ("",))[0]
        plain = [value(p, "1", keyed(k)) for k, p in enumerate(params)]
        if None in plain or name in SKIP:
            continue
        label = "%s.%s(%s)" % (cls, name, ", ".join(params))
        if static:
            targets = [i for i, p in enumerate(params) if p.endswith("[]") or p.startswith(("List", "Collection")) or cls == "System" and p == "Object"]
            for i in targets:
                ty = "Object" if params[i] == "Object" else params[i].replace("<Object>", "<Integer>")
                made = lambda m, i=i: "new Integer[] {%s, 2, 3, 4}" % m if params[i] == "Object" else value(params[i], m).replace(", 7)", ", 7, 8, 9)")
                ty = "Integer[]" if ty == "Object" else ty
                show = "Arrays.toString(x)" if ty.endswith("[]") else "x"
                call = lambda j, i=i: "%s.%s(%s)" % (cls, name, ", ".join("x" if k == i else value(p, "mark()") if k == j else plain[k] for k, p in enumerate(params)))
                for j in range(len(params)):
                    if j != i:
                        yield "kept", label, i, j, program(["%s x = %s;" % (ty, made("1")), call(j) + ";", line(show)])
                if result != "void":
                    yield "read", label, i, i, program(["%s x = %s;" % (ty, made("mark()")), line(shown(result, call(-1)))])
            continue
        ty, made, show = MADE[cls]
        made = lambda m, made=made: re.sub(r"\bM\b", m, made)
        call = lambda j: "x.%s(%s)" % (name, ", ".join(value(p, "mark()", keyed(k)) if k == j else plain[k] for k, p in enumerate(params)))
        for j in range(len(params)):
            yield "kept", label, -1, j, program(["%s x = %s;" % (ty, made("1")), call(j) + ";", line(show)])
            if result != "void":
                yield "given", label, -1, j, program(["%s x = %s;" % (ty, made("1")), line(shown(result, call(j)))])
        if result != "void":
            yield "read", label, -1, -1, program(["%s x = %s;" % (ty, made("mark()")), line(shown(result, call(-1)))])


CLASSES = """java.util.ArrayList java.util.LinkedList java.util.Vector java.util.Stack java.util.ArrayDeque java.util.HashSet java.util.LinkedHashSet java.util.TreeSet java.util.PriorityQueue
java.util.HashMap java.util.LinkedHashMap java.util.TreeMap java.util.Hashtable java.util.Properties java.util.BitSet java.util.StringJoiner java.util.concurrent.ConcurrentHashMap
java.util.concurrent.CopyOnWriteArrayList java.util.concurrent.LinkedBlockingDeque java.util.concurrent.ConcurrentLinkedQueue java.util.concurrent.ConcurrentSkipListMap
java.util.concurrent.atomic.AtomicInteger java.util.concurrent.atomic.AtomicLong java.util.concurrent.atomic.AtomicBoolean java.util.concurrent.atomic.AtomicReference
java.util.concurrent.atomic.AtomicIntegerArray java.util.concurrent.atomic.LongAdder java.util.concurrent.CompletableFuture java.lang.StringBuilder java.lang.StringBuffer java.io.StringWriter
java.io.ByteArrayOutputStream java.util.Date java.lang.ThreadLocal java.nio.IntBuffer java.nio.ByteBuffer java.util.List java.util.Map java.util.Deque static:java.util.Collections static:java.util.Arrays
static:java.lang.System""".split()


def main():
    opts = dict(a.split("=", 1) for a in sys.argv[2:])
    part, parts = map(int, opts.get("part", "0/1").split("/"))
    server, total = fuzz.Server(), Counter()
    with open(sys.argv[1], "w") as out:
        for kind, label, target, arg, files in itertools.islice(itertools.chain(called(), programs()), part, None, parts):
            q = fuzz.Program(files)
            row = fuzz.check(q, server)
            status = row["status"]
            if status == "OK":
                bad = [x["kind"] for x in row["lost"]]
                status = "lost" if any(k in fuzz.CLAIMED for k in bad) else "lost " + bad[0] if bad else "found" if sum(row["kinds"].values()) else "in the slice without influence" if row["extra"].get("ran in slice") else "no influence"
                gone = sorted({x["method"] for x in row["dead"]})
                lost = sorted({x["method"] for x in row["lost"] if x["kind"] in fuzz.CLAIMED})
                status = "pruned " + " ".join(gone) if gone else status
            total[kind, status.split(" ")[0] if status.startswith("pruned") else status] += 1
            out.write(json.dumps({"kind": kind, "call": label, "target": target, "argument": arg, "status": status, "lost": lost if row["status"] == "OK" else [], "why": row.get("why", "")[:200],
                                  "text": files["app/Main.java"].split("{ zz.P.enter(1);\n")[1].split("\n    }")[0]}) + "\n")
    for (kind, status), n in sorted(total.items()):
        print("%-6s %-32s %d" % (kind, status, n))


if __name__ == "__main__":
    main()
