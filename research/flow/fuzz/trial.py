#!/usr/bin/env python3
"""Trial corrections of the causes that the random programs found: they prove a cause and let the check look behind it. They are not proposed as final code.

trial.py DEST [cause ...]      a copy of the graph code (flow, scale) in DEST with all corrections or only with those of the named causes
The key is the number of the program in ../cases that shows the cause."""

import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
G, F, P, J, S = "flow/flowgraph.py", "flow/flowfacts.py", "flow/prune.py", "scale/javafacts.py", "scale/snapshot.py"
EDITS = [
    # values() and valueOf() of an enum give its constants
    (500, G, '''        if call.name in ANY_RESULT:
            return ANY_RESULT[call.name], (), tid''', '''        if call.name in ("values", "valueOf") and call.where != "^":
            made = tid if call.where == "" else self.type_of(mid, call.where)
            while made >= 0 and call.where == "" and s.type_facts(made)[1] != "enum":
                made = s.outer(made)
            if made >= 0 and s.type_facts(made)[1] == "enum":
                return "&%d" % made + ("[]" if call.name == "values" else ""), (), made
        if call.name in ANY_RESULT:
            return ANY_RESULT[call.name], (), tid'''),
    # the expression before :: is code
    (502, J, '''        kids = node.named_children
        if kids:
''', '''        kids = node.named_children
        if kids:
            if kids[0].type != "super":
                walk(kids[0], body, f, type_index)
'''),
    # a type variable never stands for a primitive type
    (505, G, '''CONSTANT = re.compile(''', '''BOXED = {v: k for k, v in BOXES.items()}
CONSTANT = re.compile('''),
    (505, G, '''                found.append(got)
        return self.common(mid, found)''', '''                found.append((BOXED.get(got[0], got[0]),) + tuple(got[1:]))
        return self.common(mid, found)'''),
    (507, G, '''            return (name, ((got[0], got[1]),), got[2]) if got[0] and name else none''',
     '''            return (name, (({v: k for k, v in BOXES.items()}.get(got[0], got[0]), got[1]),), got[2]) if got[0] and name else none'''),
    # c ? Integer : int is an int
    (506, G, '''        found = [x for x in found if x[0]]
        classes''', '''        found = [x for x in found if x[0]]
        plain = [BOXES.get(x[0], x[0]) for x in found]
        if len(plain) > 1 and any(x[0] in WIDER for x in found) and all(x in WIDER for x in plain):
            return next((x for x in ("double", "float", "long", "int") if x in plain), plain[0]), (), found[0][2]
        classes'''),
    # targets found by the name only: the library method can run as well, and they give no type
    (508, G, '''            return self.fitting(mid, c, self.heirs(name, argc, 60 if written else 6))''', '''            self.open.add((mid, i))
            return self.fitting(mid, c, self.heirs(name, argc, 60 if written else 6))'''),
    # the value of a lambda with a block: what its return statements give, with the variables of the lambda
    (509, F, '''        self.lambdas, self.types, self.args, self.written = 0, {}, {}, []''', '''        self.results, self.gathered = {}, []
        self.lambdas, self.types, self.args, self.written = 0, {}, {}, []'''),
    (509, F, '''    def owner(self, n):''', '''    def body_of(self, n, b, ctrl):
        self.gathered.append((set(), ctrl))
        self.visit(b, ctrl)
        got, _ = self.gathered.pop()
        self.results[n.id] = frozenset(got) if b.type == "block" else self.uses(b)

    def owner(self, n):'''),
    (509, F, '''            if b is not None:
                self.visit(b, merge(ctrl, (self.cond(frozenset([("d", f)])),)))''', '''            if b is not None:
                self.body_of(n, b, merge(ctrl, (self.cond(frozenset([("d", f)])),)))'''),
    (509, F, '''                    self.visit(b, merge(ctrl, (self.cond(frozenset([("l", i, j)])),) + called) if i is not None else merge(ctrl, called))''',
     '''                    self.body_of(x, b, merge(ctrl, (self.cond(frozenset([("l", i, j)])),) + called) if i is not None else merge(ctrl, called))'''),
    (509, F, '''            out = self.uses(n.child_by_field_name("body"))
            self.scope = outer
            return out''', '''            out = self.uses(n.child_by_field_name("body"))
            self.scope = outer
            return out | self.results.get(n.id, EMPTY)'''),
    (509, F, '''            self.visit(right, ctrl)
            self.visit(left, ctrl)
''', '''            self.visit(right, ctrl)
            atoms |= self.results.get(right.id, EMPTY)
            self.visit(left, ctrl)
'''),
    (509, F, '''        if t == "return_statement" and not self.lambdas:
''', '''        if t in ("return_statement", "throw_statement"):      # the visit gives the value of a lambda and declares the variables of patterns
            for c in n.named_children:
                self.visit(c, ctrl)
        if t == "return_statement" and self.gathered:
            got, first = self.gathered[-1]
            got |= self.uses(n).union(*[self.conds[k] for k in ctrl if k not in first])
        if t == "return_statement" and not self.lambdas:
'''),
    (509, F, '''                self.exits.append((t, label_of(n), ctrl))
            for c in n.named_children:
                self.visit(c, ctrl)
            return not self.lambdas, ()''', '''                self.exits.append((t, label_of(n), ctrl))
            return not self.lambdas, ()'''),
    # reduce(identity, operator) gives an element
    (512, G, '''        if call.name in RECAST:''', '''        if call.name == "reduce" and len(call.shapes) > 1:
            got = self.typed(mid, call.shapes[0], depth + 1)
            return ({v: k for k, v in BOXES.items()}.get(got[0], got[0]),) + tuple(got[1:])
        if call.name in ("reduce", "collect"):
            return ("Optional", args, at) if call.name == "reduce" and args else none
        if call.name in RECAST:'''),
    # an iterator, or another method, that a project class inherits from a library collection calls what the class overrides
    (514, G, '''        for u in self.held(mid, shape):
            out = out + self.entries(u)
        return list(dict.fromkeys(out))''', '''        for u in [t] if t >= 0 else self.classes(self.library(name, at)):
            if not self.declared(u, "iterator", 0):
                out = out + self.entries(u)
        for u in self.held(mid, shape):
            out = out + self.entries(u)
        return list(dict.fromkeys(out))'''),
    (514, G, '''            elif not receiver:
                out.append(self.group([m for x in ("iterator",''', '''            elif receiver and not self.declared(u, call, -1):
                out.append(self.entry_group(u))
            elif not receiver:
                out.append(self.group([m for x in ("iterator",'''),
    # the text of a record is made of its components
    (516, G, '''            elif k == "s":
                g = self.implied(mid, a)''', '''            elif k == "s":
                self.record_text(mid, a[1], cost)
                g = self.implied(mid, a)'''),
    (516, G, '''    def failure(self, mid, i, cost, up):''', '''    def record_text(self, mid, shape, cost):
        name, args, at = self.typed(mid, shape)
        for n, w in [(name, at)] + [(a[0], at) for a in args]:
            t = self.named(n, w, mid) if n and w >= 0 else -1
            for u in self.tree(t) if t >= 0 else ():
                if self.s.type_facts(u)[1] == "record" and not self.declared(u, "toString", 0):
                    for x in self.s.type_facts(u)[5]:
                        self.push(("F", (u, x)), cost + STEP["text"] + STEP["field"])

    def failure(self, mid, i, cost, up):'''),
    (516, G, '''        self.inherited_content(mid, i, c, cost)
''', '''        self.inherited_content(mid, i, c, cost)
        if c.name in TEXT and (not self.targets(mid, i) or (mid, i) in self.open):
            for x in c.shapes + (c.where,):
                self.record_text(mid, x, cost)
'''),
    # an argument is read after its patterns declared their variables
    (517, F, '''            self.visit(x, ctrl)
        for j, x in enumerate(args):
            k = self.f.anon''', '''            self.visit(x, ctrl)
        values = [v | (EMPTY if x.type == "lambda_expression" else self.uses(x)) | getattr(self, "results", {}).get(x.id, EMPTY) for v, x in zip(values, args)]
        for j, x in enumerate(args):
            k = self.f.anon'''),
    # a static initializer that throws
    (518, G, '''    def go_E(self, cost, mid):
''', '''    def go_E(self, cost, mid):
        for m in self.s.type_methods[self.s.m_type[mid]].get("<clinit>", ()):
            if m != mid and self.raises(m):
                self.push(("X", m), cost + STEP["before"])
'''),
    # a type variable that was not found out is unknown, not Object
    (520, G, '''                return self.parsed[s.m_file[t]][4][None, s.m_local[t], var][0] + name[len(var):], (), at''', '''                limit = self.parsed[s.m_file[t]][4][None, s.m_local[t], var][0]
                return (limit + name[len(var):], (), at) if limit != "Object" else none'''),
    # a field of a value of unknown type: the few fields with this name
    (522, G, '''                if p:
                    self.push(("F", p[1]) if p[0] == "F" else ("L", p[1], p[2], True), cost + (STEP["field"] if p[0] == "F" else 0))''', '''                if p:
                    self.push(("F", p[1]) if p[0] == "F" else ("L", p[1], p[2], True), cost + (STEP["field"] if p[0] == "F" else 0))
                elif a[1] != "" and not self.typed(mid, a[1])[0]:
                    same = [t for t in range(len(self.s.types)) if a[2] in self.s.type_facts(t)[5]]
                    for t in same if len(same) <= 6 else ():
                        self.push(("F", (t, a[2])), cost + STEP["field"] + 0.5 * math.log2(len(same)))'''),
    # import a.b.Outer.Middle.Inner
    (524, S, '''                outer, _, inner = q.rpartition(".")
                found = get(outer + "$" + inner, -1)''', '''                outer, inner = q, ""
                while found < 0 and "." in outer:
                    outer, _, last = outer.rpartition(".")
                    inner = "$" + last + inner
                    found = get(outer + inner, -1)'''),
    # import static of one name from several classes
    (525, G, '''        self.static_all = ''', '''        self.static_more = [defaultdict(list) for _ in snap.files]
        for fi, f in enumerate(snap.files):
            for n, static, wild in f[1][1]:
                if static and not wild:
                    self.static_more[fi][n.rsplit(".", 1)[-1]].append(n.rsplit(".", 1)[0])
        self.static_all = '''),
    (525, G, '''            for cls in [self.statics[fi][name]] if name in self.statics[fi] else self.static_all[fi]:
                t = s.type_id.get(cls, -1)''', '''            many = self.static_more[fi].get(name, ())
            if len(many) > 1:
                types = [s.type_id.get(x, s.type_id.get("$".join(x.rsplit(".", 1)), -1)) for x in many]
                return self.fitting(mid, c, [m for t in types if t >= 0 for m in self.declared(t, name, argc)])
            for cls in [self.statics[fi][name]] if name in self.statics[fi] else self.static_all[fi]:
                t = s.type_id.get(cls, -1)'''),
    # import static imports static methods only
    (536, G, '''                if t >= 0 and self.declared(t, name, argc):
                    return self.choose(mid, i, c, t, self.declared(t, name, argc), True)
''', '''                ms = [m for m in self.declared(t, name, argc) if s.m(m)[M_FLAGS] & F_STATIC] if t >= 0 else []
                if ms:
                    return self.choose(mid, i, c, t, ms, True)
'''),
    # the class of x.new Inner() is inside the class of x
    (537, F, '''                return "@%d" % self.f.class_of[n.id]
            return self.noted(n.child_by_field_name("type"))
''', '''                return "@%d" % self.f.class_of[n.id]
            if n.children[1].type == ".":
                return "N:%s|%s" % (base_type(n.child_by_field_name("type")), self.recv(n.named_children[0]))
            return self.noted(n.child_by_field_name("type"))
'''),
    (539, F, '''                    if text(ty) == "var" and v.type == "object_creation_expression" and v.id not in self.f.class_of:
                        ty = v.child_by_field_name("type")
                    x = self.declared(d.child_by_field_name("name"), ty, javafacts.dims(d))
                    if text(ty) == "var" and self.recv(v)[:1] == "|":''', '''                    if text(ty) == "var" and v.type == "object_creation_expression" and v.id not in self.f.class_of and v.children[1].type != ".":
                        ty = v.child_by_field_name("type")
                    x = self.declared(d.child_by_field_name("name"), ty, javafacts.dims(d))
                    if text(ty) == "var" and self.recv(v)[:1] in ("|", "N"):'''),
    # Class.forName(..) is a class
    (538, G, '''        if call.name in ANY_RESULT:
            return ANY_RESULT[call.name], (), tid''', '''        if call.name == "forName" and call.where in ("?Class", "T:Class"):
            return "Class", (), tid
        if call.name in ANY_RESULT:
            return ANY_RESULT[call.name], (), tid'''),
    # the table of results against the JDK; remove(int) of a list is program 360
    (540, G, '''"toLowerCase toUpperCase toChars:char isDigit''', '''"toLowerCase toUpperCase:char toChars:char[] isDigit'''),
    (540, G, '''        if (name, call.name) in RESULT:
            return RESULT[name, call.name], (), tid
        t = ''', '''        if (name, call.name) == ("System", "getenv") and not call.args:
            return "Map", (("String", ()), ("String", ())), tid
        if (name, call.name) in RESULT and not (call.name == "remove" and name == "List" and call.shapes and self.typed(mid, call.shapes[0], depth + 1)[0] in ("int", "short", "char", "byte")):
            return RESULT[name, call.name], (), tid
        t = '''),
    # more library methods that give the collection or its element; when too many methods have the name, pruning keeps them all
    (541, G, '''KEEP = {"descendingSet",''', '''KEEP = {"takeWhile", "dropWhile", "onClose", "or", "toList", "reversed", "whenComplete", "exceptionally", "orTimeout", "completeOnTimeout", "ceilingEntry", "higherEntry",
        "lowerEntry", "pollFirstEntry", "pollLastEntry", "descendingSet",'''),
    (541, G, '''ELEMENT = {"get",''', '''ELEMENT = {"push", "resultNow", "getOpaque", "accumulateAndGet", "getAndAccumulate", "compareAndExchange", "setValue", "replace", "putFirst", "putLast", "get",'''),
    (541, G, '''RENAMED = {"iterator": "Iterator",''', '''RENAMED = {**dict.fromkeys(("ceilingEntry", "higherEntry", "lowerEntry", "pollFirstEntry", "pollLastEntry"), "Entry"), "toList": "List", "iterator": "Iterator",'''),
    (541, G, '''        self.open = set()  ''', '''        self.crowd = defaultdict(set)
        self.open = set()  '''),
    (541, G, '''        if argc >= 0 and (name, argc) not in OBJECT and name not in ("toString", "getClass", "clone", "notify", "notifyAll", "wait"):
''', '''        if argc >= 0 and (name, argc) not in OBJECT and name not in ("toString", "getClass", "clone", "notify", "notifyAll", "wait"):
            many = self.heirs(name, argc, 10 ** 9)
            if len(many) > (60 if written else 6):
                self.crowd[mid].update(many)
'''),
    (541, P, '''        out.update(graph.implicit.get(mid, ()))
''', '''        out.update(graph.implicit.get(mid, ()))
        out.update(graph.crowd.get(mid, ()))
'''),
    # a kept method reference does not replace the library method that is called
    (526, G, '''                            out = self.s.targets_of[mid]
''', '''                            out = self.s.targets_of[mid]
                            if not out[i]:
                                self.open.add((mid, i))
'''),
    # a parameter of a lambda is not the object whose method takes the lambda
    (527, G, '''                if got[1] and t < 0:
                    return got[1][-1][0], got[1][-1][1], got[2]
                if got[0]:
                    return got''', '''                if got[1] and t < 0:
                    return got[1][-1][0], got[1][-1][1], got[2]
                if not code and any(rest in names for names in F.functions):
                    continue
                if got[0]:
                    return got'''),
    # Long << int is a long
    (530, F, '''                return self.recv(n.child_by_field_name("left"))       # the distance does not widen the result''', '''                a = self.recv(n.child_by_field_name("left"))
                return "!" if a == "!" else "%%%d:%s%s" % (len(a), a, a)'''),
    # nobody inherits a static method of an interface
    (531, G, '''                for m in self.s.type_methods[t].get(name, ()):
                    if self.takes(m, argc)''', '''                for m in self.s.type_methods[t].get(name, ()):
                    if t != tid and self.s.m(m)[M_FLAGS] & F_STATIC and self.s.type_facts(t)[1] == "interface":
                        continue
                    if self.takes(m, argc)'''),
    # javac puts the tables of all switches over enums of one outer class into one class: the first such switch loads all these enums
    (535, F, '''        if t in LOOPS or t in ("switch_expression", "switch_statement"):
''', '''        if t == "switch_expression":
            self.loads.append(("S:" + self.recv(n.child_by_field_name("condition")), ctrl))
        if t in LOOPS or t in ("switch_expression", "switch_statement"):
'''),
    (535, P, '''        owner = {i: f[0] for f, i in s.field_ids.items()}
''', '''        self.tables, self.top = defaultdict(set), {}
        for m in range(s.n):
            for shape, _ in graph.facts(m).loads:
                t = graph.type_of(m, shape[2:]) if shape[:2] == "S:" else -1
                if t >= 0 and s.type_facts(t)[1] == "enum":
                    top = s.m_type[m]
                    while s.outer(top) >= 0:
                        top = s.outer(top)
                    self.tables[top].add(t)
                    self.top[m] = top
        owner = {i: f[0] for f, i in s.field_ids.items()}
'''),
    (535, P, '''        for t in graph.made_in(m):
            create(t)''', '''        if m in load.top:
            new |= load.tables[load.top[m]]
        for t in graph.made_in(m):
            create(t)'''),
    # get()[0] = x
    (533, J, '''    if node.type == "field_access" and node.child_by_field_name("object").type not in''', '''    if node.type in ("method_invocation", "parenthesized_expression", "cast_expression"):
        return walk(node, body, f, type_index)
    if node.type == "field_access" and node.child_by_field_name("object").type not in'''),
]


def main():
    dest, only = Path(sys.argv[1]), {int(x) for x in sys.argv[2:]}
    shutil.rmtree(dest, ignore_errors=True)
    shutil.copytree(HERE.parent, dest / "flow")
    shutil.copytree(HERE.parents[1] / "scale", dest / "scale")
    stale = []
    for cause, file, old, new in EDITS:
        if only and cause not in only:
            continue
        s = (dest / file).read_text()
        if s.count(old) != 1:
            stale.append("%d %s: found %d times: %s" % (cause, file, s.count(old), old.strip().split("\n")[0][:100]))
            continue
        (dest / file).write_text(s.replace(old, new))
    print("\n".join(["corrections that do not fit this version of the code: %d" % len(stale)] + stale))


if __name__ == "__main__":
    main()
