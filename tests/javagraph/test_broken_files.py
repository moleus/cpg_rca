"""A file that is not Java must not stop the project: Apache Drill keeps FreeMarker templates in files with the name *.java."""

import pytest

from src.javagraph.dependence import Dependences
from src.javagraph.graph import Graph
from src.javagraph.project import Project
from src.javagraph.reading import parse
from src.javagraph.walk import Start, Walk

MAIN = b"""package a;
public class Main {
    static int value() { return 4; }
    static void go(Runnable step) { step.run(); }
    public static void main(String[] args) {
        go(() -> value());
        System.out.println("result " + value());
    }
}
"""
BROKEN = {
    "a call without a name": b'package a;\nclass T {\n  void add() {\n    <#if inputType?starts_with("Nullable")>\n  }\n}\n',
    "a method without a name": b"package a;\nclass T {\n  void (int a) { }\n  int = 4;\n}\n",
    "a type that starts with a point": b"package a;\nclass T {\n  .Main m = new .Main();\n}\n",
    "nothing": b"",
    "not text": bytes(range(256)),
}


@pytest.mark.parametrize("text", BROKEN.values(), ids=BROKEN)
def test_a_broken_file_does_not_stop_the_project(text):
    project = Project([("a/Main.java", *parse(MAIN)), ("a/T.java", *parse(text))])
    main = next(m for m, d in enumerate(project.methods) if d.name == "main")
    walk = Walk(Dependences(Graph(project)), [Start(main, 7)])
    assert "value" in {project.methods[node[1]].name for node, _ in walk.reached() if isinstance(node[1], int)}
