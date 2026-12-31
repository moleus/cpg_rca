"""Authored syntax examples with expected structural labels, no external code."""
from dataclasses import dataclass, field

from java_labels import map_sources
from projection import project


@dataclass(frozen=True)
class Case:
    name: str
    old: str | dict
    new: str | dict
    state: str
    direct: tuple = ()
    gap: tuple = ()
    inserted: tuple = ()
    overload: tuple = ()
    removed: tuple = ()
    moved: tuple = ()
    ambiguous: int = 0  # declaration count across both sides
    reason: str = ""

    def run(self):
        def files(src):
            return {"C.java": src} if isinstance(src, str) else src
        return map_sources(files(self.old), files(self.new))


A = "int a(){return 1;}"
B = "int b(){return 2;}"
C = "int c(){return 3;}"
D = "int a(){return 4;}"
G = "int a(){ping();return 1;}"
ADAPTER = "void send(Boolean b){if(b==null)return; value(b);}"
PEER = "void value(boolean b){emit(b);}"
BOX = "void value(Boolean b){emit(b);}"
DUPE = "void f(java.util.List<String> a){} void f(java.util.List<Integer> a){}"
ANON = "Object field = new Base(){void run(){ping();}};"


def body(src):
    return "class C {\n" + src + "\n}"


def case(name, old, new, *args, **kwargs):
    return Case(name, body(old), body(new), *args, **kwargs)


CASES = (
    case("substitute", A, D, "direct", direct=("C#a()",)),
    case("delete_statement", G, A, "direct", direct=("C#a()",)),
    case("insert_same_line", A, G, "needs_gap_review", gap=("C#a()",)),
    case("insert_empty_body", "void x(){}", "void x(){ping();}", "needs_gap_review", gap=("C#x()",)),
    case("new_between", A+B, A+C+B, "unknown", inserted=("C#c()",)),
    case("overload", PEER, PEER+BOX, "unknown", overload=("C#value(java.lang.Boolean)",)),
    case("adapter_and_new", ADAPTER+PEER, "void send(Boolean b){value(b);}"+PEER+BOX,
         "partial", direct=("C#send(java.lang.Boolean)",), overload=("C#value(java.lang.Boolean)",)),
    case("changed_peer", PEER+BOX, PEER+BOX.replace("emit", "write"), "direct",
         direct=("C#value(java.lang.Boolean)",)),
    case("two_direct", A+B, D+B.replace("2", "7"), "direct", direct=("C#a()", "C#b()")),
    case("two_roles", A+B, G+B.replace("2", "7"), "needs_gap_review",
         direct=("C#b()",), gap=("C#a()",)),
    case("same_method_both", A, G.replace("1", "5"), "direct", direct=("C#a()",)),
    case("removed", A+B, B, "unknown", removed=("C#a()",)),
    case("rename", A, A.replace("a()", "d()"), "unknown", moved=(("C#a()", "C#d()"),)),
    case("move_class", "class X{"+A+"} class Y{}", "class X{} class Y{"+A+"}", "unknown",
         moved=(("C$X#a()", "C$Y#a()"),)),
    Case("move_file", {"one/C.java": body(A)}, {"two/C.java": body(D)}, "unknown",
         moved=(("C#a()", "C#a()"),)),
    case("clone_hints", A+A.replace("a()", "k()"), A.replace("a()", "m()"), "unknown",
         ambiguous=3, reason="nonunique_move"),
    case("signature_drift", PEER, BOX, "unknown", ambiguous=2, reason="signature_drift"),
    case("same_erasure", "void f(java.util.List<String> x){one();}",
         "void f(java.util.List<Integer> x){two();}", "unknown",
         ambiguous=2, reason="declared_type_changed"),
    case("duplicate_erasure", DUPE, DUPE.replace("a){}", "a){ping();}"),
         "unknown", ambiguous=4, reason="duplicate_erasure"),
    Case("imported_generic", "import java.util.List;"+body("void f(List<String> l){a();}"),
         "import java.util.List;"+body("void f(List<String> l){b();}"),
         "direct", direct=("C#f(java.util.List)",)),
    Case("conflicting_import", "import p.X; import q.X;"+body("void f(X x){a();}"),
         "import p.X; import q.X;"+body("void f(X x){b();}"),
         "unknown", ambiguous=2, reason="ambiguous_import"),
    Case("changed_import", "import p.X;"+body("void f(X x){a();}"),
         "import q.X;"+body("void f(X x){b();}"), "unknown", ambiguous=2, reason="signature_drift"),
    Case("wildcard", "import p.*;"+body("void f(X x){a();}"),
         "import p.*;"+body("void f(X x){b();}"), "unknown", ambiguous=2, reason="wildcard_import"),
    case("unknown_type", "void f(X x){a();}", "void f(X x){b();}",
         "unknown", ambiguous=2, reason="unresolved_type"),
    case("bounded_variable", "<T extends Number> void f(T x){a();}",
         "<T extends Number> void f(T x){b();}", "unknown", ambiguous=2, reason="type_variable"),
    case("varargs", "void f(int... x){a();}", "void f(int... x){b();}",
         "direct", direct=("C#f(int[])",)),
    case("array_suffix", "void f(int x[]){a();}", "void f(int x[]){b();}",
         "direct", direct=("C#f(int[])",)),
    case("constructor", "C(int x){one();}", "C(int x){two();}", "direct", direct=("C#<init>(int)",)),
    Case("named_nested", "package p;"+body(A+"class Inner{"+A+"}"),
         "package p;"+body(A+"class Inner{"+D+"}"), "direct", direct=("p.C$Inner#a()",)),
    case("anonymous_twins", ANON+ANON.replace("field", "other"),
         ANON.replace("ping", "pong")+ANON.replace("field", "other"),
         "unknown", ambiguous=4, reason="local_or_anonymous"),
    case("local_owner", "void f(){class L{"+A+"}}", "void f(){class L{"+D+"}}",
         "unknown", ambiguous=4, reason="nested_class"),
    case("comment_only", A, "// offset\n"+A.replace("return", "/*x*/ return"), "no_body_change"),
    case("header_only", A, "public "+A, "unknown"),
    case("outside_edit", "int x=0;"+A, "int x=1;"+A, "unknown"),
    case("line_reorder", A+B, B+"\n"+A, "no_body_change"),
    case("case_sensitive", A+A.replace("a()", "A()"), D+A.replace("a()", "A()"),
         "direct", direct=("C#a()",)),
    Case("new_file", {}, {"C.java": body(A)}, "unknown", inserted=("C#a()",)),
    case("opaque_neighbor", "void f(X x){}"+A, "void f(X x){}"+D, "direct",
         direct=("C#a()",), ambiguous=2, reason="unresolved_type"),
    case("header_and_body", A, "public "+D, "partial", direct=("C#a()",)),
    Case("partial_parse", {"C.java": body(A), "X.java": "class X{}"},
         {"C.java": body(D), "X.java": "class X {"}, "parse_error"),
)


def short(ref):
    return ref.split("|", 1)[1].rsplit("@", 1)[0]


def check(case, report):
    u = report["unmatched"]
    actual = dict(state=report["state"], ambiguous=len(u["ambiguous"]),
                  moved=tuple(sorted((short(m["before"]), short(m["after"])) for m in u["moved"])))
    for key in ("inserted", "overload", "removed", "direct", "gap"):
        refs = u[key] if key in u else report["candidates"]["insertion_only" if key == "gap" else key]
        actual[key] = tuple(sorted(map(short, refs)))
    expected = {key: getattr(case, key) for key in actual}
    if expected != actual:
        raise AssertionError((case.name, expected, actual))
    if case.reason and not any(case.reason in r["reasons"] for r in u["ambiguous"]):
        raise AssertionError((case.name, case.reason))
    if project(report) != ("unknown", []) and report["state"] != "parse_error":
        raise AssertionError("Unexpected implicit evidence")


def summary():
    reports = []
    for case in CASES:
        report = case.run()
        check(case, report)
        reports.append(report)
    output = {"synthetic_cases": len(reports)}
    for policy in ("reviewed", "direct", "anchored", "partial"):
        views = [project(r, policy)[1] for r in reports]
        output[policy] = {"eligible": sum(bool(v) for v in views),
                          "old_targets": sum(len(g) for v in views for g in v)}
    return output


if __name__ == "__main__":
    import json
    print(json.dumps(summary(), indent=2, sort_keys=True))
