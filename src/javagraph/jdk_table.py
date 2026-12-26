"""Writes jdk.zip, the table of the types of the JDK that jdk.py reads, from class files: jmods, rt.jar or any jar.

python -m src.javagraph.jdk_table OUT.zip JAR_OR_JMOD ...

The table is the union of the inputs: a class or a member that only one of them has is kept. One member of the zip per package, a JSON object
{class: [flags, type parameters, superclass, interfaces, methods, fields]}. A type is written "java.util.Map$Entry<K,V>", "T[]", "+X" (? extends X),
"-X" (? super X), "*"; a method [name, parameter types, result, flags, type parameters]; a field name: [type, is static]. Private and package members
are left out. Flags of a class: I interface, E enum, A annotation, F final, a abstract. Of a method: s static, f final, a abstract, p protected, v varargs.
"""

import json
import struct
import sys
import zipfile
from collections import defaultdict

PACKAGES = ("java/", "javax/", "org/w3c/dom/", "org/xml/sax/")
PRIMITIVE = {"B": "byte", "C": "char", "D": "double", "F": "float", "I": "int", "J": "long", "S": "short", "Z": "boolean", "V": "void"}
PUBLIC, STATIC, FINAL, PROTECTED, BRIDGE, VARARGS, INTERFACE, ABSTRACT, SYNTHETIC, ANNOTATION, ENUM = (
    0x0001, 0x0008, 0x0010, 0x0004, 0x0040, 0x0080, 0x0200, 0x0400, 0x1000, 0x2000, 0x4000)
CLASS_FLAGS = ((INTERFACE, "I"), (ENUM, "E"), (ANNOTATION, "A"), (FINAL, "F"), (ABSTRACT, "a"))
METHOD_FLAGS = ((STATIC, "s"), (FINAL, "f"), (ABSTRACT, "a"), (PROTECTED, "p"), (VARARGS, "v"))
UTF8, INTEGER_PAIR, METHOD_HANDLE, TWO_BYTES = 1, (5, 6), 15, (7, 8, 16, 19, 20)       # tags of the constant pool


def letters(access, table):
    return "".join(letter for bit, letter in table if access & bit)


def is_visible(access):
    return bool(access & (PUBLIC | PROTECTED)) and not access & SYNTHETIC


class Signature:
    """A descriptor or a generic signature of the class file format (JVMS 4.7.9.1)."""

    def __init__(self, text):
        self.text, self.at = text, 0

    def peek(self):
        return self.text[self.at:self.at + 1]

    def take(self):
        self.at += 1
        return self.text[self.at - 1]

    def until(self, stops):
        start = self.at
        while self.text[self.at] not in stops:
            self.at += 1
        return self.text[start:self.at]

    def type(self):
        kind = self.take()
        if kind in PRIMITIVE:
            return PRIMITIVE[kind]
        if kind == "[":
            return self.type() + "[]"
        name = self.until("<;.")
        if kind == "T":
            self.take()
            return name
        args = self.type_arguments()
        while self.take() == ".":                       # an inner class of a generic class
            name, args = name + "$" + self.until("<;."), self.type_arguments()
        return name.replace("/", ".") + (f"<{','.join(args)}>" if args else "")

    def type_arguments(self):
        out = []
        if self.peek() == "<":
            self.take()
            while self.peek() != ">":
                out.append(self.take() if self.peek() == "*" else self.take() + self.type() if self.peek() in "+-" else self.type())
            self.take()
        return out

    def type_parameters(self):
        """<T:Ljava/lang/Object;U::Ljava/lang/Comparable<TU;>;> -> [[T, [bounds]], ...]"""
        out = []
        if self.peek() == "<":
            self.take()
            while self.peek() != ">":
                name, bounds = self.until(":"), []
                while self.peek() == ":":
                    self.take()
                    if self.peek() in ("L", "T", "["):
                        bounds.append(self.type())
                out.append([name, bounds or ["java.lang.Object"]])
            self.take()
        return out

    def rest(self):
        out = []
        while self.peek():
            out.append(self.type())
        return out

    def method(self):
        """(types of the parameters, type of the result)"""
        self.take()                                     # (
        params = []
        while self.peek() != ")":
            params.append(self.type())
        self.take()
        return params, self.type()


class ClassFile:
    """The parts of a class file that say how other code can use the class."""

    def __init__(self, data):
        self.data, self.at, self.pool = data, 10, {}
        self._read_pool(struct.unpack_from(">H", data, 8)[0])
        self.access, name, parent = self._numbers(3)
        self.name, self.parent = self._class(name), self._class(parent)
        self.interfaces = [self._class(k) for k in self._numbers(self._number())]
        self.fields, self.methods = self._members(), self._members()
        self.attributes = self._attributes()

    def _numbers(self, count):
        found = struct.unpack_from(f">{count}H", self.data, self.at)
        self.at += 2 * count
        return found

    def _number(self):
        return self._numbers(1)[0]

    def _read_pool(self, count):
        k = 1
        while k < count:
            tag = self.data[self.at]
            self.at += 1
            if tag == UTF8:
                size = self._number()
                self.pool[k] = self.data[self.at:self.at + size].decode("utf8", "replace")
                self.at += size
            elif tag in TWO_BYTES:
                self.pool[k] = self._number()
            else:
                self.at += 3 if tag == METHOD_HANDLE else 8 if tag in INTEGER_PAIR else 4
            k += 2 if tag in INTEGER_PAIR else 1

    def _class(self, k):
        return self.pool[self.pool[k]].replace("/", ".") if k else ""

    def _attributes(self):
        out = {}
        for _ in range(self._number()):
            name, size = struct.unpack_from(">HI", self.data, self.at)
            out[self.pool[name]] = self.data[self.at + 6:self.at + 6 + size]
            self.at += 6 + size
        return out

    def _members(self):
        """[(access, name, descriptor, generic signature or None)]"""
        out = []
        for _ in range(self._number()):
            access, name, descriptor = self._numbers(3)
            out.append((access, self.pool[name], self.pool[descriptor], self._signature(self._attributes())))
        return out

    def _signature(self, attributes):
        return self.pool[struct.unpack(">H", attributes["Signature"])[0]] if "Signature" in attributes else None

    # ---------- the record of the table ----------
    def access_in_source(self):
        """A nested class has its real access in the list of inner classes. 0 for an anonymous or a local class."""
        inner = self.attributes.get("InnerClasses", b"\0\0")
        for k in range(struct.unpack_from(">H", inner)[0]):
            info, outer, name, access = struct.unpack_from(">HHHH", inner, 2 + 8 * k)
            if self._class(info) == self.name:
                return access | self.access & FINAL if name and outer else 0
        return self.access

    def record(self):
        """None for a class that no other package can name."""
        access = self.access_in_source()
        if not is_visible(access) or self.name.endswith("-info"):
            return None
        params, parent, interfaces, written = [], self.parent, self.interfaces, self._signature(self.attributes)
        if written:
            signature = Signature(written)
            params = signature.type_parameters()
            parent, *interfaces = signature.rest()
        if access & INTERFACE or self.name == "java.lang.Object":
            parent = ""
        fields = {name: [Signature(generic or descriptor).type(), int(bool(access & STATIC))]
                  for access, name, descriptor, generic in self.fields if is_visible(access)}
        methods = [self._method(*m) for m in self.methods if is_visible(m[0]) and not m[0] & BRIDGE and m[1] != "<clinit>"]
        return [letters(access, CLASS_FLAGS), params, parent, interfaces, methods, fields]

    @staticmethod
    def _method(access, name, descriptor, generic):
        signature = Signature(generic or descriptor)
        type_params = signature.type_parameters()
        params, result = signature.method()
        erased_params, _ = Signature(descriptor).method()
        if len(params) != len(erased_params):           # the signature leaves out synthetic parameters
            params = erased_params
        return [name, params, result, letters(access, METHOD_FLAGS), type_params]


def erased(method):
    return method[0], tuple(t.split("<")[0] for t in method[1])


def add(table, name, record):
    """Keep what any of the inputs has."""
    old = table.setdefault(name, record)
    if old is not record:
        have, parents = {erased(m) for m in old[4]}, {x.split("<")[0] for x in old[3]}
        old[4] += [m for m in record[4] if erased(m) not in have]
        old[3] += [x for x in record[3] if x.split("<")[0] not in parents]
        for field, value in record[5].items():
            old[5].setdefault(field, value)


def class_files(path):
    with zipfile.ZipFile(path) as z:
        for entry in z.namelist():
            if entry.endswith(".class") and entry.removeprefix("classes/").startswith(PACKAGES):          # a jmod keeps them under classes/
                yield ClassFile(z.read(entry))


def write(out, table):
    packages = defaultdict(dict)
    for name, record in table.items():
        package, _, simple = name.rpartition(".")
        packages[package][simple] = record
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for entry, value in [("index", {p: sorted(classes) for p, classes in packages.items()}), *sorted(packages.items())]:
            info = zipfile.ZipInfo(entry, (2000, 1, 1, 0, 0, 0))              # the same input gives the same bytes
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, json.dumps(value, separators=(",", ":"), sort_keys=True), compresslevel=9)


def main():
    out, *inputs = sys.argv[1:]
    table = {}
    for path in inputs:
        for file in class_files(path):
            record = file.record()
            if record:
                add(table, file.name, record)
    write(out, table)
    print(len(table), "classes,", sum(len(r[4]) for r in table.values()), "methods")


if __name__ == "__main__":
    main()
