"""Method-level history of a repository: which methods were changed together, and which were changed by earlier bugs with the same places in the stack.

A method is identified by (file name, method name), so a moved file keeps its history and overloads share it. Only commits before the report are used.
The method of a changed line comes from the header that git prints for each hunk (the java driver) and from declarations inside the hunk.
"""

import math
import re
import subprocess
from collections import defaultdict

import numpy as np
import scipy.sparse as sp

WORD = r"[\w.$<>\[\],?&]+"
DECLARED = re.compile(r"^\s*(?:@\w+(?:\([^)]*\))?\s+)*((?:public|protected|private|static|final|synchronized|abstract|native|default)\s+)*"
                      r"(?:<[^(]*>\s+)?(?:(" + WORD + r"(?:\s*<[^(]*>)?(?:\[\])*)\s+)?(\w+)\s*\([^;]*$")
NOT_NAMES = {"if", "for", "while", "switch", "catch", "return", "new", "else", "throw", "do", "synchronized", "super", "this", "assert", "try", "case", "instanceof"}
IDLE = re.compile(r"^\s*(//.*|/?\*.*|\*/|[{}();]*)?\s*$|^\s*(import|package)\s")
MAX_METHODS = 40


def declared(text, class_name=""):
    """Method name when the line looks like the first line of a declaration."""
    m = DECLARED.match(text)
    if not m or m.group(3) in NOT_NAMES or (m.group(2) or "").split("<")[0] in NOT_NAMES | {"="} or "=" in text.split("(")[0]:
        return None
    if not m.group(2) and m.group(3) != class_name:
        return None
    return m.group(3)


def edits(lines):
    """Yield (commit time, subject, set of (file name, method name)) from `git log -p -U0`."""
    head, path, name, found = None, None, None, set()
    for line in lines:
        c = line[:1]
        if c == "@":
            if line.startswith("@@@"):
                if head:
                    yield (*head, found)
                ct, _, subject = line[3:].partition("\t")
                head, path, found = (int(ct), subject), None, set()
            elif path:
                context = line[3:].partition("@@ ")[2]
                name = declared(context, path) if context else None
        elif c == "+" or c == "-":
            if line.startswith("--- ") or line.startswith("+++ "):
                if line[4:6] in ("a/", "b/"):
                    p = line[6:].split("\t")[0].strip()
                    path = p.rsplit("/", 1)[-1][:-5] if p.endswith(".java") and not re.search(r"(^|/)(test|tests|testing)/|Test[^/]*\.java$|[^/]*Tests?\.java$", p) else None
            elif path:
                text = line[1:]
                if not IDLE.match(text):
                    d = declared(text, path)
                    if d:
                        name = d
                    if name:
                        found.add((path, name))
        elif c == "d" and line.startswith("diff --git"):
            path = name = None
    if head:
        yield (*head, found)


def log(repo):
    attributes = repo / "info" / "attributes"
    attributes.parent.mkdir(exist_ok=True)
    attributes.write_text("*.java diff=java\n")
    p = subprocess.Popen(["git", "-C", str(repo), "log", "--no-merges", "-p", "-U0", "-M", "--diff-filter=MR", "--no-color", "--no-ext-diff", "--format=@@@%ct%x09%s",
                          "HEAD", "--", "*.java"], stdout=subprocess.PIPE)
    yield from edits(x.decode("utf8", "replace").rstrip("\n") for x in p.stdout)
    if p.wait():
        raise RuntimeError("git log failed")


def frame_name(cls, method):
    return cls.split(".")[-1].split("$")[0], cls.split(".")[-1].split("$")[-1] if method == "<init>" else re.sub(r"^lambda\$(\w+)\$\d+$", r"\1", method)


class Evolution:
    def __init__(self, repo, issues, fixes, parse):
        """issues: key -> record with time and description; fixes: key -> (sha, parent, time); parse: description -> observation."""
        rows = sorted(log(repo), key=lambda r: r[0])
        self.ids = {}
        key = lambda pair: self.ids.setdefault(pair, len(self.ids))
        self.time = np.array([r[0] for r in rows], np.int64)
        bug = []
        ind, ptr = [], [0]
        by_issue = {}
        for ct, subject, found in rows:
            m = re.search(r"\b([A-Z][A-Z0-9]+-\d+)\b", subject.upper())
            fixed = m.group(1) if m and m.group(1) in issues else None
            bug.append(fixed is not None)
            ks = sorted(key(x) for x in found)
            if fixed and ks and len(ks) <= MAX_METHODS:
                by_issue[fixed] = (ct, ks)
            ind += ks
            ptr.append(len(ind))
        self.bug = np.array(bug, bool)
        self.size = np.diff(ptr)
        seen = [(ct, k, ks, {key(frame_name(f[0], f[1])) for b in parse(issues[k]["description"])["blocks"] for f in b["frames"][:40]}) for k, (ct, ks) in by_issue.items()]
        self.n = len(self.ids)
        self.x = sp.csr_matrix((np.ones(len(ind), np.float32), np.array(ind, np.int32), np.array(ptr)), shape=(len(rows), self.n))
        self.past = sorted((ct, k, ks, places) for ct, k, ks, places in seen if places)
        self.seen_in = np.zeros(self.n, np.float32)
        for _, _, _, places in self.past:
            for p in places:
                self.seen_in[p] += 1

    def at(self, now, issue):
        return View(self, now, issue)


class View:
    def __init__(self, h, now, issue):
        self.h, self.now, self.issue = h, now, issue
        self.n = int(np.searchsorted(h.time, now))
        self.x = h.x[:self.n]
        self.small = np.flatnonzero((h.size[:self.n] <= MAX_METHODS) & (h.size[:self.n] > 0))

    def churn(self):
        """Per method: changes, changes in bug fixes, changes within a year, days since the last change."""
        x, n = self.x, self.h.n
        year = np.searchsorted(self.h.time[:self.n], self.now - 365 * 86400)
        count = lambda m: np.asarray(m.sum(0)).ravel() if m.shape[0] else np.zeros(n)
        last = np.zeros(n)
        c = x.tocoo()
        np.maximum.at(last, c.col, self.h.time[c.row])
        return count(x), count(x[self.h.bug[:self.n]]), count(x[year:]), np.where(last > 0, (self.now - last) / 86400, 5000)

    def together(self, seeds, restart=0.3, steps=8):
        """seeds: {method id: weight}. Returns shares: next-commit partner, the same in bug fixes, strongest single partner, walk over commits and methods."""
        n = self.h.n
        zero = np.zeros(n, np.float32)
        x = self.x[self.small]
        if not seeds or not x.shape[0]:
            return zero, zero, zero, zero
        ids = np.array(list(seeds))
        w = np.array([seeds[i] for i in ids], np.float32)
        w /= w.sum()
        degree = np.maximum(np.asarray(x.sum(0)).ravel(), 1e-9)
        size = np.asarray(x.sum(1)).ravel()
        p0 = zero.copy()
        p0[ids] = w
        other = 1 / np.maximum(size - 1, 1)
        bug = self.h.bug[self.small]
        direct = x.T @ ((x @ (p0 / (degree + 3))) * other)
        fixes = x.T @ ((x @ (p0 / (degree + 3))) * other * bug)
        strongest = zero.copy()
        col = x.tocsc()
        for i, v in sorted(zip(ids, w), key=lambda z: -z[1])[:40]:
            rows = col.indices[col.indptr[i]:col.indptr[i + 1]]
            if len(rows):
                np.maximum(strongest, np.asarray(x[rows].sum(0)).ravel() / (len(rows) + 3), out=strongest)
        p = p0.copy()
        for _ in range(steps):
            q = x.T @ ((x @ (p / degree)) / np.maximum(size, 1))
            p = (1 - restart) * q + restart * p0
            p += (1 - p.sum()) * p0
        return direct, fixes, strongest, p

    def cases(self, places):
        """Methods changed by earlier bugs whose stack shares places with this one: {method id: score}."""
        out = defaultdict(float)
        total = len(self.h.past) + 1
        idf = {p: math.log(total / (1 + self.h.seen_in[p])) for p in places}
        norm = math.sqrt(sum(v * v for v in idf.values())) or 1
        found = []
        for ct, k, ks, ps in self.h.past:
            if ct >= self.now:
                break
            shared = places & ps
            if shared and k != self.issue:
                found.append((sum(idf[p] ** 2 for p in shared) / norm / math.sqrt(sum(math.log(total / (1 + self.h.seen_in[p])) ** 2 for p in ps) or 1), ks))
        for s, ks in sorted(found, key=lambda z: -z[0])[:30]:
            for m in ks:
                out[m] += s / math.sqrt(len(ks))
        return out
