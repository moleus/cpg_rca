"""Removes methods that cannot have run, given the log lines that are present and absent.

Three proofs that a method did not run:
1. it writes a log line on every run and the line is absent;
2. every way to enter it goes through methods that did not run;
3. it is a method of an object, and no method that may have run creates an object of its class or of a subclass.
Everything else stays. The proofs need all calls of the program and all log lines of the run.

"A method that has to call an absent one did not run" would be wrong: an exception can end it before that call.
"""

from collections import defaultdict

from .expressions import SUPER, THIS
from .syntax import ANONYMOUS_BODY, CONSTRUCTOR


class Pruning:
    def __init__(self, graph):
        self.graph, self.project = graph, graph.project
        project = self.project
        self._callees = {}
        self.on_load = {}               # class -> what runs when it is loaded
        self.on_disposal = {}           # class -> its finalize
        for t, own in enumerate(project.own_methods):
            loading = graph.initializers(t)
            if loading:
                self.on_load[t] = loading
            if "finalize" in own:
                self.on_disposal[t] = [m for m in own["finalize"] if not project.methods[m].params]
        self._selected_enums, self._top_class = defaultdict(set), {}
        for m, values in enumerate(project.values):
            for shape in values.selectors:
                self._read_selector(m, graph.types.class_of(m, shape))
        self.needs_no_object = [d.is_static or d.name[0] == "<" or project.types[t].kind in ("interface", "annotation", "enum")
                                for d, t in zip(project.methods, project.method_type)]

    def _read_selector(self, m, t):
        if t >= 0 and self.project.types[t].kind == "enum":
            top = self.project.method_type[m]
            while self.project.outer[top] >= 0:
                top = self.project.outer[top]
            self._selected_enums[top].add(t)
            self._top_class[m] = top

    def enums_loaded(self, m):
        """javac keeps one table for the switches over enums of a top class: the first of these switches loads all the enums."""
        return self._selected_enums[self._top_class[m]] if m in self._top_class else set()

    def calls_before_body(self, m):
        """super(...), this(...) and the field initializers run before anything that a constructor does itself."""
        calls = self.project.values[m].calls
        first = (i for i, site in enumerate(self.project.methods[m].calls) if site.name == CONSTRUCTOR and calls[i].receiver in (THIS, SUPER))
        return [*self.graph.calls.implicit.get(m, ()), *(t for i in first for t in self.graph.targets.of(m, i))]

    def callees(self, m):
        """(methods that the method calls, bundles of groups that a call with many targets, the library or the language can run in it)"""
        if m not in self._callees:
            library, direct = self.graph.library, set(self.graph.calls.implicit.get(m, ()))
            bundles = {library.run_by_language[m], *(library.run_by_call[m, i] for i in self.project.values[m].calls)}
            for i, (targets, site) in enumerate(zip(self.graph.targets.of_method[m], self.project.methods[m].calls)):
                if site.name == ANONYMOUS_BODY:     # the class is created here, its methods run when somebody calls them
                    continue
                if (m, i) in self.graph.target_group:
                    bundles.add(self.graph.groups.bundle([self.graph.target_group[m, i]]))
                else:
                    direct.update(targets)
            self._callees[m] = direct, bundles
        return self._callees[m]

    def may_have_run(self, roots, absent, present=()):
        """roots: methods where the run begins. absent: methods whose log line is missing. present: methods known to have run."""
        return Run(self, roots, absent, present).kept


class Run:
    """Follows the calls from the roots."""

    def __init__(self, pruning, roots, absent, present):
        self.pruning, self.graph, self.project = pruning, pruning.graph, pruning.project
        self.excluded = set(absent) - set(present)
        self.kept, self.created, self.loaded, self.halted = set(), set(), set(), set()
        self.files, self.bundles, self.groups = set(), set(), set()     # already looked at
        self.waiting = defaultdict(list)                # class -> its methods that somebody calls while no object of the class exists
        self.front = [*roots, *present]
        for m in set(self.front):
            self.create(self.project.method_type[m])
        while self.front:
            self.visit(self.front.pop())

    def create(self, t):
        """An object of the class exists now."""
        for u in self.project.ancestors[t]:
            if u not in self.created:
                self.created.add(u)
                self.front += self.waiting.pop(u, ())
                self.front += self.pruning.on_disposal.get(u, ())

    def visit(self, m):
        if m in self.kept:
            return
        pruning, library, home = self.pruning, self.graph.library, self.project.method_type[m]
        if m in self.excluded:
            if self.project.methods[m].name == CONSTRUCTOR and m not in self.halted:
                self.halted.add(m)
                self.front += pruning.calls_before_body(m)
            return
        if not pruning.needs_no_object[m] and home not in self.created:
            self.waiting[home].append(m)
            return
        self.kept.add(m)
        direct, bundles = pruning.callees(m)
        self.front += direct - self.kept
        for b in bundles - self.bundles:
            self.bundles.add(b)
            for g in self.graph.groups.of_bundle[b]:
                if g not in self.groups:
                    self.groups.add(g)
                    self.front += self.graph.groups.methods[g]
        if self.project.methods[m].name == CONSTRUCTOR:
            self.create(home)
        made = self.graph.types.classes_created(m)
        for t in made:
            self.create(t)
            self.front += library.entries(t)            # the library can call what a new object overrides
        self.load({home, *self.graph.classes_loaded[m]} | self.project.field_classes(m) | pruning.enums_loaded(m) | made
                  | self.named_in_file(self.project.method_file[m]))
        if m in library.reads_objects:                  # they are made without a constructor
            for t in library.serializable:
                self.create(t)

    def named_in_file(self, file):
        """A class named by a literal can be created by reflection or replaced by a stub."""
        if file in self.files:
            return set()
        self.files.add(file)
        for t in self.graph.library.named[file]:
            self.create_any(t)
        return self.graph.library.named[file]

    def create_any(self, t):
        for u in self.project.descendants(t):
            self.create(u)

    def load(self, classes):
        """Run the static blocks of the classes and of their supertypes."""
        front = set(classes)
        while front:
            t = front.pop()
            if t not in self.loaded:
                self.loaded.add(t)
                self.front += self.pruning.on_load.get(t, ())
                if self.project.types[t].kind == "enum":        # its constants may be classes of their own
                    self.create_any(t)
                front.update(self.project.supers[t])
