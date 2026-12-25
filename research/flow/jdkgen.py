"""Write the table of the types of the JDK that jdk.py reads, from class files: jmods, rt.jar or any jar.

python jdkgen.py OUT.zip JAR_OR_JMOD ...            only java.*, javax.*, org.w3c.dom and org.xml.sax
python jdkgen.py --all OUT.zip JAR ...              every package, for the libraries of a project

The table is the union of the inputs: a class or a member that only one of them has is kept. One member of the zip per package, a JSON object
{class: [flags, type parameters, superclass, interfaces, methods, fields]}. A type is written "java.util.Map$Entry<K,V>", "T[]", "+X" (? extends X),
"-X" (? super X), "*"; a method [name, parameter types, result, flags, type parameters]; a field name: [type, static]. Private and package members are left out.
Flags of a class: I interface, E enum, A annotation, F final, a abstract. Of a method: s static, f final, a abstract, p protected, v varargs."""

import json
import struct
import sys
import zipfile
from collections import defaultdict

PACKAGES = ("java/", "javax/", "org/w3c/dom/", "org/xml/sax/")
BASIC = {"B": "byte", "C": "char", "D": "double", "F": "float", "I": "int", "J": "long", "S": "short", "Z": "boolean", "V": "void"}


class Signature:
    """A descriptor or a generic signature of the class file format (JVMS 4.7.9.1)."""

    def __init__(self, text):
        self.s, self.i = text, 0

    def peek(self):
        return self.s[self.i] if self.i < len(self.s) else ""

    def take(self):
        self.i += 1
        return self.s[self.i - 1]

    def until(self, stops):
        start = self.i
        while self.s[self.i] not in stops:
            self.i += 1
        return self.s[start:self.i]

    def type(self):
        c = self.take()
        if c in BASIC:
            return BASIC[c]
        if c == "[":
            return self.type() + "[]"
        if c == "T":
            name = self.until(";")
            self.i += 1
            return name
        name, args = self.until("<;."), []                    # c == "L"
        while True:
            if self.peek() == "<":
                self.i += 1
                args = []
                while self.peek() != ">":
                    w = self.peek()
                    if w == "*":
                        self.i += 1
                        args.append("*")
                    elif w in "+-":
                        self.i += 1
                        args.append(w + self.type())
                    else:
                        args.append(self.type())
                self.i += 1
            if self.take() == ";":
                break
            name, args = name + "$" + self.until("<;."), []       # an inner class of a generic class
        return name.replace("/", ".") + ("<%s>" % ",".join(args) if args else "")

    def parameters(self):
        """<T:Ljava/lang/Object;U::Ljava/lang/Comparable<TU;>;> -> [[T, [bounds]], ...]"""
        out = []
        if self.peek() == "<":
            self.i += 1
            while self.peek() != ">":
                name, bounds = self.until(":"), []
                while self.peek() == ":":
                    self.i += 1
                    if self.peek() not in ":>" and self.s[self.i] in "LT[":
                        bounds.append(self.type())
                out.append([name, bounds or ["java.lang.Object"]])
            self.i += 1
        return out


def parse(data):
    """(binary name, record) of one class file, None for a class that no other package can name."""
    if data[:4] != b"\xca\xfe\xba\xbe":
        return None
    count, pos, pool = struct.unpack_from(">H", data, 8)[0], 10, {}
    i = 1
    while i < count:
        tag = data[pos]
        pos += 1
        if tag == 1:
            n = struct.unpack_from(">H", data, pos)[0]
            pool[i] = data[pos + 2:pos + 2 + n].decode("utf8", "replace")
            pos += 2 + n
        elif tag in (7, 8, 16, 19, 20):
            pool[i] = struct.unpack_from(">H", data, pos)[0]
            pos += 2
        elif tag == 15:
            pos += 3
        elif tag in (5, 6):
            pos += 8
            i += 1
        else:
            pos += 4
        i += 1
    cls = lambda k: pool[pool[k]].replace("/", ".") if k else ""
    access, this, parent, n = struct.unpack_from(">HHHH", data, pos)
    pos += 8
    interfaces = [cls(k) for k in struct.unpack_from(">%dH" % n, data, pos)]
    pos += 2 * n

    def attributes():
        nonlocal pos
        out = {}
        n = struct.unpack_from(">H", data, pos)[0]
        pos += 2
        for _ in range(n):
            name, size = struct.unpack_from(">HI", data, pos)
            out[pool[name]] = data[pos + 6:pos + 6 + size]
            pos += 6 + size
        return out

    def members():
        nonlocal pos
        out = []
        n = struct.unpack_from(">H", data, pos)[0]
        pos += 2
        for _ in range(n):
            flags, name, desc = struct.unpack_from(">HHH", data, pos)
            pos += 6
            a = attributes()
            sig = pool[struct.unpack(">H", a["Signature"])[0]] if "Signature" in a else None
            out.append((flags, pool[name], pool[desc], sig))
        return out

    fields, methods = members(), members()
    own = attributes()
    name = cls(this)
    inner = own.get("InnerClasses", b"")
    for k in range(struct.unpack_from(">H", inner)[0] if inner else 0):
        info, outer, simple, flags = struct.unpack_from(">HHHH", inner, 2 + 8 * k)
        if cls(info) == name:
            if not simple or not outer:                          # anonymous or local
                return None
            access = flags | access & 0x0010
    if not access & (0x0001 | 0x0004) or access & 0x1000 or name.endswith("-info"):
        return None
    flags = "".join(c for bit, c in ((0x0200, "I"), (0x4000, "E"), (0x2000, "A"), (0x0010, "F"), (0x0400, "a")) if access & bit)
    if "Signature" in own:
        s = Signature(pool[struct.unpack(">H", own["Signature"])[0]])
        parameters, up, ups = s.parameters(), s.type(), []
        while s.peek():
            ups.append(s.type())
    else:
        parameters, up, ups = [], cls(parent), interfaces
    if access & 0x0200 or name == "java.lang.Object":
        up = ""
    out = []
    for acc, mname, desc, sig in methods:
        if not acc & (0x0001 | 0x0004) or acc & (0x1000 | 0x0040) or mname == "<clinit>":      # private, package, synthetic, bridge
            continue
        s = Signature(sig or desc)
        own_parameters = s.parameters()
        s.i += 1                                                  # (
        ps = []
        while s.peek() != ")":
            ps.append(s.type())
        s.i += 1
        if sig and len(ps) != len(descriptor(desc)):              # the signature leaves out synthetic parameters
            ps = descriptor(desc)
        ret = s.type()
        mflags = "".join(c for bit, c in ((0x0008, "s"), (0x0010, "f"), (0x0400, "a"), (0x0004, "p"), (0x0080, "v")) if acc & bit)
        out.append([mname, ps, ret, mflags, own_parameters])
    kept = {}
    for acc, fname, desc, sig in fields:
        if acc & (0x0001 | 0x0004) and not acc & 0x1000:
            kept[fname] = [Signature(sig or desc).type(), int(bool(acc & 0x0008))]
    return name, [flags, parameters, up, ups, out, kept]


def descriptor(desc):
    """Parameter types of a descriptor."""
    s, out = Signature(desc), []
    s.i = 1
    while s.peek() != ")":
        out.append(s.type())
    return out


def erased(method):
    return method[0], tuple(t.split("<")[0] for t in method[1])


def merge(table, name, record):
    old = table.get(name)
    if old is None:
        table[name] = record
        return
    have = {erased(m) for m in old[4]}
    old[4] += [m for m in record[4] if erased(m) not in have]
    for k, v in record[5].items():
        old[5].setdefault(k, v)
    old[3] += [u for u in record[3] if u.split("<")[0] not in {x.split("<")[0] for x in old[3]}]


def classes(path, everything):
    with zipfile.ZipFile(path) as z:
        for entry in z.namelist():
            name = entry[8:] if entry.startswith("classes/") else entry          # a jmod keeps them under classes/
            if name.endswith(".class") and (everything or name.startswith(PACKAGES)) and not name.startswith("META-INF/"):
                got = parse(z.read(entry))
                if got:
                    yield got


def main():
    args = sys.argv[1:]
    everything = "--all" in args
    out, *inputs = [a for a in args if a != "--all"]
    table = {}
    for path in inputs:
        for name, record in classes(path, everything):
            merge(table, name, record)
    packages = defaultdict(dict)
    for name, record in table.items():
        package, _, simple = name.rpartition(".")
        packages[package][simple] = record
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        def write(entry, value):
            info = zipfile.ZipInfo(entry, (2000, 1, 1, 0, 0, 0))              # the same input gives the same bytes
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, json.dumps(value, separators=(",", ":"), sort_keys=True), compresslevel=9)
        write("index", {p: sorted(v) for p, v in packages.items()})
        for p, v in sorted(packages.items()):
            write(p, v)
    print(len(table), "classes,", sum(len(r[4]) for r in table.values()), "methods,", len(packages), "packages")


if __name__ == "__main__":
    main()
