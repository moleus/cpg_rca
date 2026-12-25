"""What a method of this folder may know about one bug, the same for all, and how its answer becomes a line of the table of last.py."""

import collections
import re
import sys
from functools import cached_property
from pathlib import Path

import numpy as np
from scipy.sparse import csr_matrix

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent), str(HERE.parents[1] / "scale")]

import bench
import prune
import words
from javafacts import M_END, M_NAME, M_START


class Bug:
    def __init__(self, x, record, trace=None):
        """x: from bench.opened with BENCH_VIEW=line. record: messages and normal runs. trace: when every method was entered first."""
        self.x, self.record, self.trace = x, record, trace
        self.methods = sorted(x.good)
        self.at = {m: i for i, m in enumerate(self.methods)}
        self.truth = np.array([m in x.truth for m in self.methods])
        self.reporter, self.line = x.starts[0][:2] if x.starts else (None, 0)
        self.sources = {}

    # ---------- text ----------
    def rows(self, m):
        fi = self.x.snap.m_file[m]
        if fi not in self.sources:
            self.sources[fi] = self.x.text(fi).decode("utf8", "replace").split("\n")
        return self.sources[fi]

    def code(self, m):
        f = self.x.snap.m(m)
        return "\n".join(self.rows(m)[f[M_START] - 1:f[M_END]])

    def comment(self, m):
        """The comment that stands directly before the method."""
        rows, end = self.rows(m), self.x.snap.m(m)[M_START] - 1
        i = end
        while i and rows[i - 1].strip().startswith("//"):
            i -= 1
        if i == end and i and rows[i - 1].strip().endswith("*/"):
            i -= 1
            while i and "/*" not in rows[i]:
                i -= 1
        return "\n".join(rows[i:end])

    def classes(self, m):
        """Names of the classes around the method."""
        return [n for n in self.x.snap.type_facts(self.x.snap.m_type[m])[0].split("$") if not n.isdigit()]

    @cached_property
    def message(self):
        return " ".join(self.record["messages"])

    @cached_property
    def failing_line(self):
        rows = self.rows(self.reporter) if self.reporter is not None else []
        return rows[self.line - 1] if 0 < self.line <= len(rows) else ""

    @cached_property
    def failing_method(self):
        return self.code(self.reporter) if self.reporter is not None else ""

    def report(self, whole):
        """(summary, description) as words: the message and the line that reported the failure; the text of the method with this line."""
        def read(code):
            names, strings, comments = words.lex(code)
            return [w for n in names for w in words.split(n, whole)] + [w for t in strings + comments for w in words.of_text(t, whole)]
        return words.of_text(self.message, whole) + read(self.failing_line), read(self.failing_method)

    @cached_property
    def documents(self):
        """A method as one text: names of its classes, its comment, its code."""
        return [[w for c in self.classes(m) for w in words.split(c)] + words.of_code(self.comment(m) + "\n" + self.code(m)) for m in self.methods]

    @cached_property
    def fields(self):
        """A method as the four fields of BLUiR."""
        out = [[], [], [], []]
        for m in self.methods:
            own = self.x.snap.m(m)[M_NAME]
            own = self.classes(m)[-1:] if own[0] == "<" else [own]
            names, _, comments = words.lex(self.comment(m) + "\n" + self.code(m))
            for field, part in zip(out, ([w for c in self.classes(m) for w in words.split(c, True)], [w for n in own for w in words.split(n, True)],
                                         [w for n in names if n not in own for w in words.split(n, True)], [w for t in comments for w in words.of_text(t, True)])):
                field.append(part)
        return out

    # ---------- logs, calls, runs ----------
    def lines(self, share):
        """(methods with a log line in the order of their first run, methods whose line is absent)."""
        if not share:
            return [], frozenset()
        present, absent = bench.lines(self.x, share)
        order = self.first_run
        return sorted(present, key=lambda m: (order.get(m, 1 << 60), m)), frozenset(absent)

    @cached_property
    def recorded(self):
        """Number of a method in the records -> method. The records and the graph were made from the same files, the first line can differ by an annotation."""
        by = collections.defaultdict(list)
        snap = self.x.snap
        for m in self.methods:
            by[snap.path(m), snap.m(m)[M_NAME]].append(m)

        def find(file, start, name):
            near = [(abs(snap.m(m)[M_START] - start), m) for m in by.get((file, name), ()) if abs(snap.m(m)[M_START] - start) <= 3]
            return min(near)[1] if near else None
        return find

    @cached_property
    def first_run(self):
        out = {}
        for i, (_, first, *_) in (self.trace["runs"][0]["nodes"] if self.trace else {}).items():
            r = self.record["methods"][int(i)]
            m = self.recorded(r["file"], r["start"], r["name"])
            if m is not None:
                out[m] = min(first, out.get(m, first))
        return out

    def calls(self, node):
        """Methods that a method can enter. ("g", number) stands for a group: many methods of which a library or the language can run any."""
        if type(node) is tuple:
            return self.x.graph.groups[node[1]]
        direct, groups = prune.callees(self.x.graph, node)
        return list(direct) + [("g", g) for g in groups]

    @cached_property
    def call_table(self):
        """The same as a table methods x methods."""
        n, direct, enters, members = len(self.methods), [], [], []
        for m in self.methods:
            for t in self.calls(m):
                if type(t) is tuple:
                    enters.append((self.at[m], t[1]))
                elif t in self.at:
                    direct.append((self.at[m], self.at[t]))
        for g in {g for _, g in enters}:
            members += [(g, self.at[t]) for t in self.x.graph.groups[g] if t in self.at]

        def table(pairs, shape):
            t = csr_matrix((np.ones(len(pairs)), tuple(np.array(pairs, int).reshape(-1, 2).T)), shape=shape)
            t.sum_duplicates()
            return t
        size = len(self.x.graph.groups)
        out = (table(direct, (n, n)) + table(enters, (n, size)) @ table(members, (size, n))).tocsr()
        out.setdiag(0)
        out.eliminate_zeros()
        out.data[:] = 1
        return out

    @cached_property
    def spectrum(self):
        """(ef, ep, nf, np): failing and passing tests that run the method, that do not run it. From the records. The failing tests were taken out of the suite before the passing
        ones were counted; when that did not work (leak), they are subtracted."""
        r = self.record
        ef, runs = np.zeros(len(self.methods)), np.zeros(len(self.methods))
        for i, (_, tests) in r["counts"].items():
            q = r["methods"][int(i)]
            m = self.recorded(q["file"], q["start"], q["name"])
            if m is not None:
                runs[self.at[m]] = max(runs[self.at[m]], max(0, tests - r["failing_covered"].get(i, 0) * r["leak"]))
        for i, tests in r["failing_covered"].items():
            q = r["methods"][int(i)]
            m = self.recorded(q["file"], q["start"], q["name"])
            if m is not None:
                ef[self.at[m]] = max(ef[self.at[m]], tests)
        passing = r["tests_run"] - r["failing_runs"] * r["leak"]
        return ef, runs, r["failing_runs"] - ef, np.maximum(0, passing - runs)

    # ---------- answer ----------
    @cached_property
    def size(self):
        """Letters of code of every method, as last.py counts them."""
        out, lengths = [], {}
        for m in self.methods:
            fi, f = self.x.snap.m_file[m], self.x.snap.m(m)
            if fi not in lengths:
                lengths[fi] = [len(r) + 1 for r in self.x.text(fi).split(b"\n")]
            out.append(sum(lengths[fi][f[M_START] - 1:f[M_END]]))
        return np.array(out)

    def place(self, score, absent=frozenset()):
        """[methods to choose from, place of the best cause, letters of code up to it, methods with a better score, methods with the same score as the cause, causes among them].
        The place is the worst among equal scores, 0 when the cause is not in the list.
        score: a number per method, larger is better, -inf for a method that the answer does not have; or {method: distance}."""
        if isinstance(score, dict):
            score = np.array([-float(score.get(m, np.inf)) for m in self.methods])
        inside = np.array([m not in absent for m in self.methods])
        score = np.where(inside, score, -np.inf)
        best = score[self.truth].max(initial=-np.inf)
        if best == -np.inf:
            return [int(inside.sum()), 0, 0, 0, 0, 0]
        before, equal = score >= best, score == best
        return [int(inside.sum()), int(before.sum()), int(self.size[before].sum()), int((score > best).sum()), int(equal.sum()), int((equal & self.truth).sum())]

    @cached_property
    def kind(self):
        """The columns of last.py that sort the bugs into groups."""
        x = self.x
        x.graph.slice(x.starts, x.known, barred=x.barred)
        path = bench.way(x, x.truth)
        here = {x.snap.path(self.reporter)} if x.starts else set()
        return [int(v) for v in (path[0] if path else 99, bool(path and path[1]), bool(x.starts) and self.reporter not in x.tests, not {x.snap.path(m) for m in x.truth} & here)]
