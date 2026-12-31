"""Generate old-keyed transformations independently of train and both parsers."""
from random import Random


def examples():
    rng = Random(731041)
    for i, typ in enumerate(("int", "long", "double", "short")):
        owner = "Cell" + str(rng.randrange(10000))
        key = "p." + owner
        x, y = rng.sample(range(3, 80), 2)
        fn = "measure" + str(i)
        sig = f"int {fn}({typ} v)"
        # Each pair is constructed from one old declaration and its edit.
        expr = ["(int)v + N", "(int)v * N", "v < N ? 0 : 1", "N - (int)v"][i]
        old = sig + " {return " + expr.replace("N", str(x)) + ";}"
        # Change only the literal, even if a generated identifier has digits.
        edit = sig + " {return " + expr.replace("N", str(y)) + ";}"
        a = key + f"#{fn}({typ})"
        b = key + "#log()"
        log = "void log() {count++;}"
        ins = log.replace("count++;", ["count++; count++;", "count += 1; count++;",
                                          "if (count > 0) count++;", "count++; count--;"][i])
        field = "int count;"
        sib = f"int {fn}(boolean v) {{return v ? 1 : 0;}}"
        cons = f"{owner}() {{count = {x};}}"
        cons2 = f"{owner}() {{count = {y};}}"
        ctor = key + "#<init>()"

        def pair(family, left, right, d=(), gap=(), amb=()):
            def source(block):
                return {owner + ".java": "package p;\nclass "+owner+" {\n"+field+"\n"+block+"\n}"}
            return family, source(left), source(right), d, gap, amb

        yield pair("overload_exact", sib+old, edit+sib, (a,))
        yield pair("constructor", cons, cons2, (ctor,))
        yield pair("trivia", old, "/* outer */\n"+old.replace("return", "return /* n */"))
        yield pair("insertion_only", log, ins, (), (b,))
        yield pair("insertion_empty", "void log(){}", log, (), (b,))
        yield pair("same_body_mixed", old, edit.replace("return", "count++; return"), (a,))
        yield pair("mixed_overload", sib+log+old, ins+edit+sib, (a,), (b,))
        yield pair("mixed_multiple", cons+log+old, edit+cons2+ins, (a, ctor), (b,))
        nested = "static class Node { %s }"
        inner = key + "$Node#" + fn + f"({typ})"
        yield pair("named_nested", old+nested % old, old+nested % edit, (inner,))
        yield pair("mixed_named", log+nested % old, nested % edit+ins, (inner,), (b,))
        name, left, right, *_ = pair("mixed_files", old, edit)
        left["Side.java"] = "package p; class Side {int count;"+log+"}"
        right["Side.java"] = "package p; class Side {int count;"+ins+"}"
        yield name, left, right, (a,), ("p.Side#log()",), ()

        # Certain direct edits next to unresolved changes remain misses on refusal.
        yield pair("header_body", old+log, "final "+edit+ins, (a,), (b,))
        yield pair("new_overload", old+log, edit+sib+ins, (a,), (b,))
        yield pair("rename", old, old.replace(fn, "renamed"), (), (), (a,))
        yield pair("rename_peer", old+log+cons, old.replace(fn, "renamed")+ins+cons2,
                   (ctor,), (b,), (a,))
        yield pair("signature", old+log, edit.replace(typ+" v", "float v")+ins, (), (b,), (a,))
        yield pair("move_owner", old+log, nested % old+ins, (), (b,), (a,))
        yield pair("field_body", old+log, "boolean flag;"+edit+ins, (a,), (b,))
        for family, wrap in [
            ("local", "void enclosing(){class L { %s }}"),
            ("anonymous", "Object enclosing(){return new Object(){ %s };}"),
        ]:
            # Both inner declarations occur on source line 4.
            inner_owner = "$L" if family == "local" else "$?anon4"
            child = key + inner_owner + f"#{fn}({typ})"
            yield pair(family, wrap % old+log+cons, wrap % edit+ins+cons2,
                       (ctor,), (b,), (key+"#enclosing()", child))
