"""Reads the sources of a project from a directory."""

import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from .project import Project, is_production
from .syntax import EMPTY_FILE, SyntaxTree
from .values import EMPTY_VALUES, read_values

RECURSION_LIMIT = 20000         # a long chain of calls or string sums is a deep tree
FILES_FOR_ONE_PROCESS = 100
BROKEN_FILE = (RecursionError, AttributeError, IndexError, TypeError)       # the syntax tree of a file with errors has holes


def parse(data):
    """(SourceFile, [MethodValues]) of one file; empty for a file that cannot be read."""
    try:
        tree = SyntaxTree(data)
        source = tree.source_file()
    except BROKEN_FILE:
        return EMPTY_FILE, []
    try:
        return source, read_values(tree)
    except BROKEN_FILE:
        return source, [EMPTY_VALUES] * len(source.methods)


def parse_all(sources):
    if len(sources) <= FILES_FOR_ONE_PROCESS:
        sys.setrecursionlimit(max(RECURSION_LIMIT, sys.getrecursionlimit()))
        return [parse(data) for data in sources]
    with ProcessPoolExecutor(os.cpu_count(), initializer=sys.setrecursionlimit, initargs=(RECURSION_LIMIT,)) as pool:
        return list(pool.map(parse, sources, chunksize=16))


def read_project(root):
    """Project of all Java files under the directory, without tests and generated code."""
    root = Path(root)
    paths = sorted(p.relative_to(root).as_posix() for p in root.rglob("*.java") if p.is_file())
    paths = [p for p in paths if is_production(p)]
    return Project([(path, *parsed) for path, parsed in zip(paths, parse_all([(root / p).read_bytes() for p in paths]))])
