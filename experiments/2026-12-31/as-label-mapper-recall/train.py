"""Small hand-written train set. Truth uses exact old owner, name and parameters."""
def examples():
    x = "int x(){return 3;}"
    y = "int y(){return 8;}"
    changed = "int x(){return 6;}"
    gap = "int y(){int n=0; return 8;}"
    for name, old, new, direct, inserted, ambiguous in [
        ("direct", x, changed, ("A#x()",), (), ()),
        ("gap", y, gap, (), ("A#y()",), ()),
        ("mixed", x+y, changed+gap, ("A#x()",), ("A#y()",), ()),
        ("rename", x+y, changed+gap.replace("y()", "z()"), ("A#x()",), (), ("A#y()",)),
        ("header", x+y, "final "+changed+gap, ("A#x()",), ("A#y()",), ()),
        ("trivia", x, x+" // note", (), (), ()),
    ]:
        yield (name, {"A.java": "class A {\n"+old+"\n}"},
               {"A.java": "class A {\n"+new+"\n}"}, direct, inserted, ambiguous)
