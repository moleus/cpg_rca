#!/usr/bin/env python3
"""A language model reads the first methods of a list and names the five most likely causes. The rules are in PROTOCOL.md.

reading.py input TOPS TABLES OUT.jsonl.gz FIXTURES.zip ...    texts of the methods of both lists (BENCH_VIEW=line; TOPS: folder with *.tops.json of last.py)
reading.py ask INPUT.jsonl.gz OUT.jsonl [LIMIT]                 one question for each bug and list that has the cause; answers are added, finished ones are skipped
reading.py report INPUT.jsonl.gz ANSWERS.jsonl RANKS            the registered comparison
reading.py show INPUT.jsonl.gz BUG LIST                         one question

LIST_LENGTH=60: input takes that many first methods of a list instead of 20, for reading_long.py

MASK=1: names of classes and methods of the project are replaced by neutral ones, the same in the whole question. A model that knows the project by heart cannot use this then.
"""

import concurrent.futures
import csv
import gzip
import json
import os
import re
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "scale")]

LISTS = {"text": "lines10.tsup", "graph": "logs10.tsupgl"}          # without and with the graph, the same log lines
SIZE, LETTERS, REPORTER = 20, 2500, 5000
MODEL = "claude-haiku-5-5"
SYSTEM = "You locate the root cause of a failure in a Java project. You answer with JSON only."
TASK = ("A run of a Java program failed. You see the method that reported the failure, its line is marked with >>>, and the message. The defect is in another method. "
        "Below are candidate methods from the same version of the source code. Read them and name the five that most likely contain the defect, the most likely first. "
        'Answer: {"ids": [five candidate numbers]}')


def source(x, m, letters, mark=0):
    from javafacts import M_END, M_START
    f = x.snap.m(m)
    lines = x.text(x.snap.m_file[m]).decode("utf8", "replace").split("\n")[f[M_START] - 1:f[M_END]]
    at = mark - f[M_START]
    if mark and 0 <= at < len(lines):
        lines[at] = ">>> " + lines[at]
        while sum(map(len, lines[:at + 1])) + at > letters:            # the marked line stays in the text
            lines, at = lines[1:], at - 1
    return "\n".join(lines)[:letters]


def texts(tops, tables, out, zips):
    import numpy as np
    import bench
    from javafacts import M_NAME, M_PARAMS, M_START
    assert bench.VIEW == "line"
    sys.setrecursionlimit(20000)
    length = int(os.environ.get("LIST_LENGTH", SIZE))
    store = bench.Store(zips, 10 ** 9)
    store.fresh()
    lists = {k: json.loads(next(Path(tops).rglob(v + ".tops.json")).read_text()) for k, v in LISTS.items()}
    npz = {f.stem: f for f in Path(tables).rglob("*.npz")}
    messages = {}
    for f in sorted(Path(os.environ["RECORDS"]).rglob("*.json.gz")):
        messages[f.name.split(".")[0]] = f

    def work(name):
        z = np.load(npz[name])
        if not z["hard"]:
            return []
        x = bench.opened(store, name)
        ms = sorted(x.good)
        assert len(ms) == len(z["y"]) and {ms[i] for i in np.flatnonzero(z["y"])} == x.truth & x.good, name
        here, line = x.starts[0][:2]
        shown = sorted({i for v in lists.values() for i in v[name][:length]})
        label = lambda m: f"{x.label(m)}({', '.join(p[1] if isinstance(p, (tuple, list)) else str(p) for p in x.snap.m(m)[M_PARAMS])})"
        return [{"case": name, "message": "\n".join(json.load(gzip.open(messages[name], "rt"))["messages"])[:1500], "reporter": label(here), "report": source(x, here, REPORTER, line),
                 "lists": {k: v[name][:length] for k, v in lists.items()}, "truth": [int(i) for i in np.flatnonzero(z["y"])],
                 "methods": {str(i): [label(ms[i]), source(x, ms[i], LETTERS)] for i in shown}}]
    rows = [r for rs in bench.split(sorted(n for n in store.bugs if n in npz), os.cpu_count(), work) for r in rs]
    with gzip.open(out, "wt") as h:
        h.writelines(json.dumps(r) + "\n" for r in sorted(rows, key=lambda r: r["case"]))
    print(len(rows), "bugs")


def rows_of(path):
    paths = sorted(Path(path).rglob("*.jsonl.gz")) if Path(path).is_dir() else [path]
    return [json.loads(x) for p in paths for x in gzip.open(p, "rt")]


def question(r, name):
    parts = [f"[{k + 1}] {r['methods'][str(i)][0]}\n{r['methods'][str(i)][1]}" for k, i in enumerate(r["lists"][name])]
    return f"{TASK}\n\nMessage:\n{r['message']}\n\nReported by {r['reporter']}:\n{r['report']}\n\nCandidates:\n" + "\n\n".join(parts)


KEPT = ("java.lang", "java.lang.reflect", "java.lang.annotation", "java.util", "java.util.function", "java.util.concurrent", "java.util.concurrent.atomic", "java.util.regex", "java.util.stream", "java.util.zip",
        "java.io", "java.nio", "java.nio.charset", "java.nio.file", "java.math", "java.net", "java.text", "java.time", "java.sql")
WORDS = {"if", "for", "while", "switch", "catch", "synchronized", "return", "super", "this", "new", "throw", "assert", "else", "do", "try", "case"}
TESTS = {"Test", "Assert", "TestCase", "ComparisonFailure", "AssertionFailedError", "assertEquals", "assertTrue", "assertFalse", "assertNull", "assertNotNull", "assertSame", "assertNotSame", "assertArrayEquals",
         "assertThat", "assertThrows", "fail"}
NOT_CODE = re.compile(r'"(?:\\.|[^"\\\n])*"|/\*.*?\*/|//[^\n]*', re.S)


def library_names():
    """Names of the usual classes of the JDK, of their methods and of the test library: they stay as they are."""
    import jdk
    table = jdk.Table()
    out = set(TESTS)
    for package in KEPT:
        for simple in table.names.get(package, ()):
            out |= set(simple.split("$")) | {x if isinstance(x, str) else x[0] for x in table.get(f"{package}.{simple}")[4]}
    return out


def masked(text, r, library):
    """The question with neutral names: Type1, Type2 for classes, method1, method2 for methods that are not in the JDK. Variables, fields, literals and comments stay, but a replaced name is replaced there too."""
    labels = [v[0] for v in r["methods"].values()] + [r["reporter"]]
    code = " ".join(labels) + NOT_CODE.sub(" ", " ".join([r["report"]] + [r["methods"][str(i)][1] for k in LISTS for i in r["lists"][k]]))
    types = {x for x in re.findall(r"\b[A-Z]\w*", code) if re.search("[a-z]", x)} | {x for x in re.findall(r"\b(?:[a-z]\w*\.)+([A-Z]\w*[a-z]\w*)", r["message"])}
    methods = set(re.findall(r"\b([a-z_]\w*)\s*\(", code)) - WORDS
    names = (types | methods) - library
    new, count = {}, {"Type": 0, "method": 0}

    def name(m):
        x = m[0]
        if x not in names:
            return x
        if x not in new:
            kind = "Type" if x in types else "method"
            count[kind] += 1
            new[x] = f"{kind}{count[kind]}"
        return new[x]
    text = re.sub(r"\b(?:org|com|net|io)(?:\.[a-z]\w*)+(?=\.)", lambda m: m[0] if m[0].startswith("org.junit") else "library", text)
    return re.sub(r"\b[A-Za-z_]\w*", name, text)


def call(text):
    cmd = ["claude", "-p", "--model", MODEL, "--output-format", "json", "--tools", "", "--setting-sources", "", "--strict-mcp-config", "--disable-slash-commands", "--no-session-persistence",
           "--system-prompt", SYSTEM]
    d = json.loads(subprocess.run(cmd, input=text, capture_output=True, text=True, timeout=300, cwd="/tmp/rc26/empty").stdout)
    if d.get("is_error") or not d.get("total_cost_usd"):
        raise RuntimeError(str(d.get("result"))[:200])
    return d


def ask(path, out, limit=10 ** 9):
    out = Path(out)
    done = {(a["case"], a["list"]) for a in map(json.loads, out.open())} if out.exists() else set()
    todo = [(r, k) for r in rows_of(path) for k in LISTS if (r["case"], k) not in done and set(r["truth"]) & set(r["lists"][k])][:int(limit)]
    print(len(todo), "questions", flush=True)
    failed, library = 0, library_names() if os.environ.get("MASK") else None

    def one(job):
        r, k = job
        d = call(masked(question(r, k), r, library) if library else question(r, k))
        found = re.search(r'"ids"\s*:\s*\[([\d,\s]*)\]', d["result"])
        ids = [int(i) for i in re.findall(r"\d+", found[1])] if found else []
        return {"case": r["case"], "list": k, "ids": ids, "text": "" if ids else d["result"][:500], "cost": d["total_cost_usd"], "models": list(d.get("modelUsage", {})), "usage": d.get("usage", {})}
    with out.open("a") as h, concurrent.futures.ThreadPoolExecutor(int(os.environ.get("JOBS", 4))) as pool:
        for f in concurrent.futures.as_completed([pool.submit(one, j) for j in todo]):
            try:
                h.write(json.dumps(f.result()) + "\n")
                h.flush()
            except Exception as e:
                failed += 1
                print("FAILED", repr(e)[:200], flush=True)
                if failed == 12:                                    # the limit of the account or the network: stop, the next start goes on from here
                    pool.shutdown(wait=False, cancel_futures=True)
                    sys.exit("too many failures")


def report(path, answers, ranks):
    import last
    rows = {r["case"]: r for r in rows_of(path)}
    said = {(a["case"], a["list"]): a["ids"] for a in map(json.loads, open(answers))}
    first = {k: {r[0]: int(r[3]) for r in csv.reader(next(Path(ranks).rglob(v + ".csv")).open())} for k, v in LISTS.items()}
    places, bad = defaultdict(dict), defaultdict(int)
    for name, r in rows.items():
        for k in LISTS:
            places[k][name] = first[k][name] or 10 ** 6
            order = r["lists"][k]
            if not set(r["truth"]) & set(order):
                places["read " + k][name] = max(places[k][name], SIZE + 1)
                continue
            ids = [i for i in dict.fromkeys(said[name, k]) if 1 <= i <= len(order)]
            bad[k] += len(ids) < 5
            mine = [order[i - 1] for i in ids] + [i for j, i in enumerate(order) if j + 1 not in ids]
            places["read " + k][name] = 1 + min(mine.index(t) for t in r["truth"] if t in mine)
    names = sorted(rows)
    print(len(names), "bugs; answers with fewer than five numbers:", dict(bad))
    for k, v in places.items():
        print(f"{k:11s} first 1, 3, 5, 10, 20:", *[sum(v[n] <= q for n in names) for q in (1, 3, 5, 10, 20)])
    for title, a, b in (("PRIMARY the list of the graph against the list without it, both read", "read graph", "read text"), ("reading the list of the graph against its own order", "read graph", "graph"),
                        ("reading the list without the graph against its own order", "read text", "text"), ("no reading: the graph against no graph", "graph", "text")):
        for q in (5, 1, 3):
            print(f"{title}, first {q}:", last.compare(places, a, b, names, lambda p: p <= q))


if __name__ == "__main__":
    what, *args = sys.argv[1:]
    if what == "input":
        texts(args[0], args[1], args[2], args[3:])
    elif what == "show":
        row = next(r for r in rows_of(args[0]) if r["case"] == args[1])
        print(masked(question(row, args[2]), row, library_names()) if os.environ.get("MASK") else question(row, args[2]))
    else:
        {"ask": ask, "report": report}[what](*args)
