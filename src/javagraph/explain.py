"""Tells in words how the walk came from the observed line to a method."""

from .dependence import (ARGUMENT, BEFORE, CALL, CAUGHT, CHANGE, CONDITION, ELEMENTS, EXCEPTION, FAILED, FAILURE, FIELD, FILLED, GROUP_EXCEPTION, GROUP_RESULT,
                         GROUP_RUN, LIBRARY, LOAD, OBJECTS, RESULT, RUN_THERE, RUNNER, SITE, START, VARIABLE, method_of_node)
from .syntax import CONSTRUCTOR, STATIC_BLOCK


class Explainer:
    def __init__(self, walk):
        self.walk, self.graph, self.project = walk, walk.graph, walk.graph.project

    def name(self, m):
        """Class.method, new Class for a constructor."""
        cls, method = self.project.types[self.project.method_type[m]].name.replace("$", "."), self.project.methods[m].name
        return {CONSTRUCTOR: f"new {cls}", STATIC_BLOCK: f"static block of {cls}"}.get(method, f"{cls}.{method}")

    def at(self, m, line=0):
        return f"{self.project.path(m).rsplit('/', 1)[-1]}:{line or self.project.methods[m].start}"

    def steps(self, m):
        """Phrases from the observed line to method m, [] when no way was found."""
        path, out = self.walk.path({m}), []
        for node, after in zip(path, [*path[1:], None]):
            is_named_next = after and (node[0], after[0]) in ((CALL, RESULT), (CAUGHT, FAILURE), (CAUGHT, FAILED), (FAILURE, EXCEPTION), (BEFORE, BEFORE))
            phrase = self._PHRASES[node[0]](self, *node[1:]) if node[0] in self._PHRASES and not is_named_next else None
            if phrase and phrase not in out:
                out.append(phrase)
            if method_of_node(node) == m:
                break
        return out

    def _change(self, m, k, up):
        change = self.walk.dependences.change(m, k)
        word = "may change" if change.is_possible else "changed" if change.is_content else "written"
        return f"{word} in {self.name(m)} ({self.at(m, change.line)})"

    def _start(self, m, line, whole):
        return f"{self.name(m)} ({self.at(m, line)})"

    def _variable(self, place, up):
        values = self.project.values[place.method]
        name = place.name.split("~")[0]
        found = values.assignments.get(place.name)
        kind = "parameter" if place.name in values.params else "variable"
        return f"{kind} {name} ({self.at(place.method, found[0].line if found else 0)})"

    def _field(self, place):
        return f"field {self.project.types[place.owner].name.replace('$', '.')}.{place.name}"

    def _call(self, m, i, up):
        call = self.project.values[m].calls.get(i)
        return f"call of {self.project.methods[m].calls[i].name} ({self.at(m, call.line)})" if call else None

    def _failed(self, m, i, up):
        return f"exception from {self.project.methods[m].calls[i].name} ({self.at(m, self.project.values[m].calls[i].line)})"

    def _condition(self, m, k, up):
        values = self.project.values[m]
        line = next((s.start for s in values.statements if s.sources == values.conditions[k]), 0)
        return f"condition ({self.at(m, line)})" if line else None

    def _site(self, m, i):
        call = self.project.values[m].calls.get(i)
        return f"called in {self.name(m)} ({self.at(m, call.line if call else 0)})"

    def _argument(self, m, i, k, end):
        return f"argument {k + 1} given in {self.name(m)} ({self.at(m, self.project.values[m].calls[i].line)})"

    _PHRASES = {
        START: _start, VARIABLE: _variable, FIELD: _field, CALL: _call, FAILED: _failed, CONDITION: _condition, SITE: _site, ARGUMENT: _argument,
        RESULT: lambda self, m: f"result of {self.name(m)} ({self.at(m)})", EXCEPTION: lambda self, m: f"exception from {self.name(m)} ({self.at(m)})",
        FILLED: lambda self, m, k: f"argument {k + 1} is changed in {self.name(m)} ({self.at(m)})",
        RUNNER: lambda self, m, k: f"{self.name(m)} gets the code as argument {k + 1} ({self.at(m)})",
        GROUP_RESULT: lambda self, g: "called by a library or by the language", GROUP_RUN: lambda self, g: "run by a library or by the language",
        LIBRARY: lambda self, name: f"library {name}", CHANGE: _change, CAUGHT: _failed, GROUP_EXCEPTION: lambda self, g: "exception through a library",
        FAILURE: lambda self, m: f"failure inside {self.name(m)} ({self.at(m)})",
        LOAD: lambda self, m, conditions: f"class loaded in {self.name(m)} ({self.at(m)})",
        OBJECTS: _site, ELEMENTS: _site, RUN_THERE: _site,
    }
