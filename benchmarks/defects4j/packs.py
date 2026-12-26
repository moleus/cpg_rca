"""Packed bugs of Defects4J: every source file once, and per bug the list of files, the failing line, the fixed methods and the methods that ran."""

import hashlib
import json
import os
import pickle
import re
import traceback
import zipfile
from pathlib import Path

from src.javagraph import expressions, syntax, values
from src.javagraph.graph import Graph
from src.javagraph.project import Project
from src.javagraph.reading import parse
from src.javagraph.walk import Start

CACHE = Path(os.environ.get("JAVAGRAPH_CACHE", "/tmp/javagraph"))
TESTS = "T/"        # the packs put the test sources under this folder
TEST_ANNOTATION = re.compile(r"@(?:[\w.]+\.)?(?:Test|Theory|ParameterizedTest|RepeatedTest|TestFactory|TestTemplate)\b")


class Packs:
    def __init__(self, paths):
        self.zip_of_bug, self.zip_of_source, self._open = {}, {}, {}
        for path in paths:
            for name in zipfile.ZipFile(path).namelist():
                folder, _, rest = name.partition("/")
                if folder == "blobs":
                    self.zip_of_source[rest] = path
                else:
                    self.zip_of_bug[rest.removesuffix(".json")] = path
        code = b"".join(Path(module.__file__).read_bytes() for module in (syntax, expressions, values))
        self.cache = CACHE / hashlib.sha1(code).hexdigest()[:12]
        self.cache.mkdir(parents=True, exist_ok=True)

    def read(self, path, name):
        """Every process opens the archives itself: a fork shares the position in the file."""
        key = os.getpid(), path
        if key not in self._open:
            self._open[key] = zipfile.ZipFile(path)
        return self._open[key].read(name)

    def record(self, bug):
        return json.loads(self.read(self.zip_of_bug[bug], f"bugs/{bug}.json"))

    def source(self, sha):
        return self.read(self.zip_of_source[sha], f"blobs/{sha}")

    def parsed(self, sha):
        """The versions of one project share most files, so parsed files are kept on disk."""
        file = self.cache / sha
        if file.exists():
            return pickle.loads(file.read_bytes())
        found = parse(self.source(sha))
        temporary = file.with_name(f"{sha}.{os.getpid()}")
        temporary.write_bytes(pickle.dumps(found, 5))
        temporary.replace(file)
        return found


class Bug:
    """One bug as an engineer sees it: the sources and the line that reported the failure. Its stack trace stays unknown."""

    def __init__(self, packs, name):
        self.packs, self.name, self.record = packs, name, packs.record(name)
        self.project = project = Project([(path, *packs.parsed(sha)) for path, sha in self.record["files"]])
        ids = {(project.path(m), d.start, d.name): m for m, d in enumerate(project.methods)}
        known = [ids.get(tuple(key), -1) for key in self.record["methods"]]
        self.truth = {known[k] for k in self.record["truth"]} - {-1}
        self.ran = {known[k] for k in self.record["ran"]} - {-1}
        self.tests = {m for m in range(len(project.methods)) if project.path(m).startswith(TESTS)}
        self.starts = [self._failing_line()]
        self.failing = self.starts[0].method
        test = project.type_id.get(self.record["trigger"][0], -1)
        homes = {project.path(self.failing)} | {project.paths[project.type_file[t]] for t in (project.ancestors[test] if test >= 0 else ())}
        self.other_tests = {m for m in self.tests if project.path(m) not in homes}
        self.candidates = {m for m, d in enumerate(project.methods) if m not in self.tests and not d.is_abstract and not d.is_field}
        self.is_hard = self.failing not in self.truth
        self.graph = Graph(project)
        self.roots, self.not_run = self._entered([m for m in range(len(project.methods)) if project.path(m) in homes])

    def _failing_line(self):
        """The first line of the stack trace in a method of the project."""
        project, record = self.project, self.record
        for cls, method, line in (frame for block in record["stack"] for frame in block):
            m = project.find_frame(cls, method, line)
            if m >= 0:
                return Start(m, line)
        cls, method = record["trigger"]
        path = TESTS + cls.replace(".", "/") + ".java"
        return Start(next(m for m, d in enumerate(project.methods) if d.name == method and project.path(m) == path), 0)

    def _entered(self, methods):
        """(where the failing run enters the project, tests that did not run). The framework runs only the test that failed, so the other tests of its
        files are no entry points; those that no method calls did not run."""
        name = self.record["trigger"][1].split("[")[0]
        if not any(self.project.methods[m].name == name for m in methods):
            return methods, set()
        others = {m for m in methods if self.project.methods[m].name != name and self.project.path(m).startswith(TESTS) and self._is_test(m)}
        return [m for m in methods if m not in others], {m for m in others if not self.graph.callers.get(m)}

    def _is_test(self, m):
        decl = self.project.methods[m]
        lines = self.source(self.project.method_file[m]).decode("utf8", "replace").split("\n")[decl.start - 1:decl.end]
        head = re.split(rf"\b{re.escape(decl.name)}\s*\(", "\n".join(lines), maxsplit=1)[0]        # the annotations and the type of the result
        return decl.name.startswith("test") and not decl.params or TEST_ANNOTATION.search(head) is not None

    def source(self, file):
        return self.packs.source(self.record["files"][file][1])


def in_processes(items, jobs, work):
    """[work(item)] computed in several forks. An item that fails is reported and left out."""
    pipes = []
    for job in range(jobs):
        reader, writer = os.pipe()
        if not os.fork():
            os.close(reader)
            done = []
            for item in items[job::jobs]:
                try:
                    done.append(work(item))
                except Exception:
                    print("FAILED", item, traceback.format_exc(), flush=True)
            with os.fdopen(writer, "wb") as h:
                pickle.dump(done, h)
            os._exit(0)
        os.close(writer)
        pipes.append(reader)
    out = []
    for reader in pipes:
        with os.fdopen(reader, "rb") as h:
            out += pickle.load(h)
    return out
