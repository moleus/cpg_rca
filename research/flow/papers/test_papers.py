"""python test_papers.py: every method on a small example. The expected numbers come from the example of the paper where it has one, otherwise from its formula by hand."""

import sys
import textwrap
import types
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent), str(HERE.parents[1] / "scale")]

import bluir
import bm25
import buglocator
import check_cases
import flowfacts
import inquest
import javafacts
import pathidea
import prfl
import sbest
import spectrum
import compare
import words
from bugs import Bug
from corpus import Corpus, normalized
from flowgraph import FlowGraph
from javafacts import M_NAME
from slicing import LEVEL, Slice
from snapshot import Snapshot


def close(a, b, digits=4):
    assert np.allclose(np.asarray(a, float), np.asarray(b, float), atol=0.6 * 10 ** -digits), (a, b)


# ---------- words ----------
def test_stems():
    """Examples of Porter's paper."""
    for pair in """caresses:caress ponies:poni ties:ti cats:cat feed:feed agreed:agre plastered:plaster motoring:motor sing:sing conflated:conflat troubled:troubl sized:size hopping:hop
                   falling:fall hissing:hiss failing:fail filing:file happy:happi sky:sky relational:relat conditional:condit vietnamization:vietnam predication:predic feudalism:feudal
                   triplicate:triplic electrical:electr hopeful:hope goodness:good revival:reviv allowance:allow replacement:replac adoption:adopt activate:activ effective:effect
                   probate:probat rate:rate cease:ceas controll:control roll:roll running:run delegating:deleg""".split():
        a, b = pair.split(":")
        assert words.stem(a) == b, (a, words.stem(a), b)


def test_words_of_code():
    names, strings, comments = words.lex('int isCommitable = f(TypeDeclaration.x); // it\'s a "note"\nString s = "a // b"; char c = \'"\'; /* end */')
    assert names == ["isCommitable", "f", "TypeDeclaration", "x", "String", "s", "c"] and strings == ['"a // b"'] and len(comments) == 2
    assert words.split("TypeDeclaration") == ["type", "declar"] and words.split("isCommitable") == ["commit"]               # the two names of the BugLocator paper; "is" is a stop word
    assert words.split("XMLReader2_getAverage", True) == ["xml", "reader", "averag", words.stem("xmlreader2_getaverage")] or words.split("getAverage") == ["get", "averag"]


# ---------- text ----------
def test_bm25():
    c = Corpus([["a", "b", "b"], ["a", "c"], ["c", "c", "c", "d"]])
    # b: idf = ln(2.5 / 1.5) = 0.510826; tf part = 2 / (1.2 * (0.25 + 0.75 * 3 / 3) + 2) = 0.625
    close(bm25.score(c, ["b"]), [0.319266, 0, 0], 6)
    # c twice: idf = ln(1.5 / 2.5) = -0.510826; tf part 1 / (1.2 * (0.25 + 0.75 * 2 / 3) + 1) = 0.526316 and 3 / (1.2 * (0.25 + 0.75 * 4 / 3) + 3) = 0.666667
    close(bm25.score(c, ["c", "c", "unknown"]), [0, -0.537712, -0.681101], 6)


def test_buglocator():
    c = Corpus([["a", "b"], ["a", "a", "c"], ["c", "d", "d", "d"]])
    # weights in document 2: a (ln 2 + 1) * ln 1.5 = 0.686514, c 0.405465, length 0.797310; the query: 0.405465 twice, length 0.573414
    # product 0.442759, cosine 0.968434; the document has 3 words, N = 0.5, g = 0.622459
    close(buglocator.cosine(c, ["a", "c"])[1], 0.968434, 5)
    close(buglocator.score(c, ["a", "c"])[1], 0.602810, 5)
    # document 1: product 0.405465 ** 2 = 0.164402, length sqrt(0.164402 + 1.098612 ** 2) = 1.171041, cosine 0.244832, N = 0, g = 0.5
    close(buglocator.score(c, ["a", "c"])[0], 0.122416, 5)
    close(normalized([3, 1, 2]), [1, 0, 0.5])
    assert buglocator.score(c, ["unknown"]).tolist() == [0, 0, 0]


def test_bluir():
    # field 1: two documents of 1 word; "x" in document 1: idf = ln(3 / 1.5) = 0.693147, tf = 1 / (1 + 1) = 0.5, query 1000 / 1001 = 0.999001 -> 0.239987
    # field 2: documents of 1 and 3 words, mean 2; "x" twice in document 2: tf = 2 / (2 + 0.7 + 0.3 * 1.5) = 0.634921 -> 0.304747
    fields = [Corpus([["x"], ["y"]]), Corpus([["z"], ["x", "x", "y"]])]
    close(bluir.score(fields, [["x"]]), [0.239987, 0.304747], 5)
    close(bluir.score(fields, [["x"], ["x"]]), [0.479974, 0.609494], 5)                                                        # the searches are added


# ---------- Pathidea ----------
def test_pathidea_logs():
    """Figure 4: the two stack traces and the snippet."""
    assert pathidea.log_score(["SequenceFile", "ReduceTask"], []) == {"SequenceFile": 1.0, "ReduceTask": 0.5}
    close(list(pathidea.log_score(["InMemoryFileSystem", "FileSystem", "ReduceTask"], []).values()), [1, 0.5, 0.33], 2)
    assert pathidea.log_score([], ["ReduceTask", "ReduceTask"]) == {"ReduceTask": 0.1}
    assert pathidea.log_score(list(range(12)), [])[11] == 0.1


FIGURE5 = {"run_task": ["JobConfiguration.getUseNewReducer", "runNewReducer", "runOldReducer"], "runNewReducer": ["createReducer", "createReduceContext", "Reducer.run"],
           "runOldReducer": ["ReduceValuesIter", "informReduceProcess"]}


def test_pathidea_paths():
    """Figure 5: the log has the lines of run_task and runNewReducer and not the line of runOldReducer."""
    calls = lambda m: FIGURE5.get(m, [])
    on, called = pathidea.on_paths(calls, ["run_task", "runNewReducer", "run_task"], {"runOldReducer"})
    assert on == {"run_task", "runNewReducer"}
    assert called == {"JobConfiguration.getUseNewReducer", "runNewReducer", "createReducer", "createReduceContext", "Reducer.run"}
    links = {"a": ["x", "y", "z"], "x": ["b"], "y": ["x", "w"], "b": ["c"], "z": []}
    assert pathidea.on_paths(lambda m: links.get(m, []), ["a", "b"])[0] == {"a", "x", "y", "b"}                                 # every path, not only the shortest
    assert pathidea.on_paths(lambda m: links.get(m, []), ["a", "b"], between=False)[0] == {"a", "b"}
    assert pathidea.on_paths(lambda m: links.get(m, []), ["b", "a"])[0] == {"a", "b"}                                           # no way from b to a
    links = {"a": [("g", 1)], ("g", 1): ["x", "y"], "x": ["b"], "b": ["c"]}                                                     # a library runs x or y
    assert pathidea.on_paths(lambda m: links.get(m, []), ["a", "b"]) == ({"a", "x", "b"}, {"x", "y", "b", "c"})


def test_pathidea_score():
    # similarity 0, 0.5, 1 after N; a log line for unit 0, the trace has unit 1, the path has units 1 and 2: 0.1, 0.5 + 1 + 0.1, 1 + 0.2
    close(pathidea.final([0.2, 0.3, 0.4], pathidea.log_score([1], [0]), {1, 2}), [0.1, 1.6, 1.2])
    long = ["w"] * 800 + ["a", "b"]
    close(pathidea.similarity([long, ["a"], ["c"]], ["a", "b"])[0], buglocator.cosine(Corpus([["w"] * 800, ["a", "b"], ["a"], ["c"]]), ["a", "b"])[1])


# ---------- slices ----------
def built(source):
    data = textwrap.dedent(source).encode()
    snap = Snapshot([("A.java", javafacts.parse(data))])
    snap.build(False)
    graph = FlowGraph(snap, [flowfacts.parse(data)])
    line = next(i for i, s in enumerate(data.decode().split("\n"), 1) if "SEED" in s)
    return graph, check_cases.owner(snap, "A.java", line), line, lambda m: snap.type_facts(snap.m_type[m])[0] + "." + snap.m(m)[M_NAME]


def sliced(source, kind):
    graph, m, line, name = built(source)
    return {name(k): d for k, d in Slice(graph, kind).run([(m, line)]).items()}


FIGURE1 = """
    class Vector {
      Object[] elems; int count;
      Vector() { elems = new Object[10]; }
      void add(Object p) { this.elems[count++] = p; }
      Object get(int ind) { return this.elems[ind]; }
      int size() { return count; }
    }
    class SessionState {
      Vector names;
      void setNames(Vector v) { this.names = v; }
      Vector getNames() { return this.names; }
    }
    class Main {
      static SessionState state = new SessionState();
      static SessionState getState() { return state; }
      Vector readNames(InputStream input) {
        Vector firstNames = new Vector();
        while (!eof(input)) {
          String fullName = readFullName(input);
          int spaceInd = fullName.indexOf(' ');
          String firstName = fullName.substring(0, spaceInd - 1);
          firstNames.add(firstName);
        }
        return firstNames;
      }
      boolean eof(InputStream in) { return in.available() == 0; }
      String readFullName(InputStream in) { return in.toString(); }
      void printNames(Vector firstNames) {
        for (int i = 0; i < firstNames.size(); i++) {
          String firstName = (String) firstNames.get(i);
          System.out.print("FIRST NAME: " + firstName); // SEED
        }
      }
      void main(String[] args) {
        Vector firstNames = readNames(new FileInputStream(args[0]));
        SessionState s = getState();
        s.setNames(firstNames);
        SessionState t = getState();
        printNames(t.getNames());
      }
    }"""


def test_thin_slice_of_figure_1():
    thin, full, wider = (sliced(FIGURE1, k) for k in ("thin", "full", "wider"))
    # line 24 -> 23 (its variable) -> 8 (return in get) -> 5 (the store in add) -> 17 (the argument) -> 16 (the wrong substring)
    assert thin["Main.printNames"] == 0 and thin["Vector.get"] == 2 and thin["Vector.add"] == 3 and thin["Main.readNames"] == 4
    # outside the thin slice of the paper: everything about the Vector object itself and the SessionState
    assert not {"SessionState.setNames", "SessionState.getNames", "Main.getState", "Vector.size", "Main.eof"} & thin.keys()
    # two differences, see slicing.py: the array and its elements are one place (the constructor), and substring() is made of fullName, so the slice goes on after line 16
    assert thin["Vector.<init>"] == 3 and all(thin[m] > thin["Main.readNames"] for m in thin.keys() - {"Main.printNames", "Vector.get", "Vector.add", "Vector.<init>", "Main.readNames"})
    # "a slice seeded with line 24 includes all the code in the example"
    assert {"Main.main", "SessionState.setNames", "SessionState.getNames", "Main.getState", "Vector.size", "Vector.add", "Vector.get", "Vector.<init>", "Main.readNames"} <= full.keys()
    # the expansion ends in the traditional slice and keeps the thin slice in front
    assert wider.keys() >= full.keys() and all(wider[m] == d for m, d in thin.items()) and min(wider[m] for m in wider.keys() - thin.keys()) >= LEVEL


def test_thin_slice_of_figure_4():
    source = """
    class File {
      boolean open;
      File() { init(); this.open = true; }
      void init() { }
      boolean isOpen() { return this.open; }
      void close() { this.open = false; }
    }
    class Main {
      void readFromFile(File f) {
        boolean open = f.isOpen();
        if (!open)
          throw new ClosedException(); // SEED
      }
      void main() {
        File f = new File();
        Vector files = new Vector();
        files.add(f);
        File g = (File) files.get(0);
        g.close();
        File h = (File) files.get(0);
        readFromFile(h);
      }
    }"""
    thin = sliced(source, "thin")
    # section 4.1: the thin slice of the condition is {3, 4, 5, 9, 10}; main, which closes the file, comes only with an explanation of the aliasing
    assert thin == {"Main.readFromFile": 0, "File.isOpen": 3, "File.<init>": 4, "File.close": 4}, thin
    wider = sliced(source, "wider")
    assert LEVEL < wider["Main.main"] < 2 * LEVEL                                                                                # one explanation


def test_order_of_the_search():
    source = """
    class A {
      int far() { return 1; }
      int near() { return far(); }
      int other() { return 2; }
      void run() { check(near(), other()); } // SEED
      void unused() { far(); }
    }"""
    graph, m, line, name = built(source)
    s = Slice(graph)
    got = {name(k): d for k, d in s.run([(m, line)]).items()}
    assert got == {"A.run": 0, "A.near": 1, "A.other": 1, "A.far": 2}, got
    assert {name(k): d for k, d in s.queue().items()} in ({"A.run": 0, "A.near": 1, "A.other": 2, "A.far": 3}, {"A.run": 0, "A.near": 2, "A.other": 1, "A.far": 3})
    only = {k for k in range(graph.s.n) if name(k) != "A.near"}
    assert {name(k) for k in Slice(graph, "full", only).run([(m, line)])} == {"A.run", "A.other"}


def test_full_slice_on_the_conformance_programs():
    """The full slice holds every proven cause that the weighted walk of this project holds."""
    marked = 0
    for folder in sorted(p for p in (HERE.parent / "cases").iterdir() if p.is_dir()):
        sources = {str(p.relative_to(folder)): p.read_bytes() for p in sorted(folder.rglob("*.java"))}
        snap = Snapshot([(p, javafacts.parse(s)) for p, s in sources.items()])
        snap.build(False)
        graph = FlowGraph(snap, [flowfacts.parse(s) for s in sources.values()])
        marks = {k: [(p, i) for p, s in sources.items() for i, row in enumerate(s.decode().split("\n"), 1) if "// " + k in row] for k in ("LOG", "CAUSE")}
        starts = [(check_cases.owner(snap, p, i), i, True, 0.0) for p, i in marks["LOG"]]
        starts = [s for s in starts if s[0] is not None]
        walk, full, wider = graph.slice(starts), Slice(graph).run(starts), Slice(graph, "wider").run(starts)
        for m in {check_cases.owner(snap, p, i) for p, i in marks["CAUSE"]} - {None}:
            marked += 1
            assert m not in walk or m in full and m in wider, (folder.name, snap.m(m)[M_NAME])
    assert marked > 100


# ---------- tests ----------
def test_spectrum():
    """Table 1 of the paper on DStar, eight statements, two failing and four passing tests."""
    ef, nf, ep = np.array([2, 2, 2, 2, 2, 0, 0, 2]), np.array([0, 0, 0, 0, 0, 2, 2, 0]), np.array([4, 4, 4, 4, 1, 3, 3, 4])
    assert spectrum.dstar(ef, ep, nf).tolist() == [1, 1, 1, 1, 4, 0, 0, 1]
    # Ochiai of the same table: 2 / sqrt(2 * 6) and 2 / sqrt(2 * 3)
    close(spectrum.ochiai(ef, ep, nf), [0.57735] * 4 + [0.816497, 0, 0, 0.57735], 5)
    assert spectrum.dstar(np.array([1]), np.array([0]), np.array([0]))[0] == np.inf


def test_prfl():
    """Section 3 of the paper: t1 runs m1, m2, m3; t2 runs m2."""
    from scipy.sparse import csr_matrix
    calls = csr_matrix((3, 3))
    m, t = prfl.ranks(csr_matrix(np.array([[1, 1, 1], [0, 1, 0.0]])), calls, True, constrained=False)
    cut = lambda x: (np.floor(np.array(x) * 1000) / 1000).tolist()                                                           # the paper cuts after three digits
    close([*m, *t], [0.061, 0.290, 0.061, 0.262, 0.326], 3)
    m, t = prfl.ranks(csr_matrix(np.array([[1, 1, 1], [0, 1, 0], [1, 0, 1.0]])), calls, True, constrained=False)                 # the second example, t4 fails as well
    assert cut([*m, *t]) == [0.099, 0.213, 0.099, 0.198, 0.238, 0.151]
    # equations 7 to 11 with calls m1 -> m2, m1 -> m3 and one failing test, three rounds by hand: m = 1, then m2 / m1 = (1/3 + 0.0005) / (1/3 + 0.002)
    calls = csr_matrix(np.array([[0, 1, 1], [0, 0, 0], [0, 0, 0.0]]))
    m, t = prfl.ranks(csr_matrix(np.ones((1, 3))), calls, True, rounds=3)
    close(m, [1, 0.995526, 0.995526], 6)
    # equation 12 and the last step: a method that no failing test runs has no failing tests
    ef, ep, nf, np_ = prfl.spectra(csr_matrix(np.array([[1, 1, 0.0]])), csr_matrix(np.array([[1, 0, 1.0], [1, 0, 0]])), csr_matrix((3, 3)))
    close(ef, [1, 1, 0])
    assert ep[0] == 2 and ep[1] == 0 and 0 < ep[2] < 2 and nf[2] == 1
    assert np.argmax(prfl.score(np.array([[1, 1, 0.0]]), np.array([[1, 0, 1.0], [1, 0, 0]]), np.zeros((3, 3)))) == 1


def test_sbest():
    from scipy.sparse import csr_matrix
    # 16 tests; method 0 (10 lines) is seen in the failing run and run by 2 tests, method 1 by the same two and by one more, method 2 by the other 14
    runs = np.array([[1, 1, 0], [1, 1, 0], [0, 1, 1]] + [[0, 0, 1]] * 13, float)
    got = sbest.score(csr_matrix(runs), {0}, [10, 5, 5], [])
    close(got, [1, 2 / np.sqrt(2 * 3), 0])                                    # only two tests cover something of method 0, they stand in for the failing ones
    close(sbest.score(csr_matrix(runs), {0}, [10, 5, 5], [2]), [1, 2 / np.sqrt(2 * 3), 1])
    # more than 15 candidates: the ones with the most lines. Methods 0 (10 lines) and 2 (5 lines) are seen: tests 0, 1 have 10, the other 14 have 5, the last one is left out
    close(sbest.score(csr_matrix(runs), {0, 2}, [10, 5, 5], []), [2 / np.sqrt(15 * 2), 3 / np.sqrt(15 * 3), 13 / np.sqrt(15 * 14)])


def test_inquest():
    paths = [["net", "client"], ["net", "server"], ["disk"]]
    texts = [["x", "x"], ["x", "y"], ["y", "y", "y"]]
    # the report names file 2 and has the words server and y. S1: 2. S2: 1. S3 among files 2 and 1: 2 has y three times, 1 once
    got = inquest.rank_files([2], paths, texts, ["server", "y"])
    close(got, [0, 1 / 61 + 1 / 62, 2 / 61], 6)
    assert inquest.score(np.array([0, 0.5, 0.2]), [0, 1, 2, 2], [["y"], ["z"], ["y"], ["z"]], ["y"])[0] == -np.inf


# ---------- places ----------
def test_place():
    bug = types.SimpleNamespace(methods=[5, 6, 7, 8], truth=np.array([False, True, False, True]), size=np.array([10, 20, 30, 40]))
    place = lambda *a: Bug.place(bug, *a)
    assert place(np.array([3, 2, 2, 1.0])) == [4, 3, 60, 1, 2, 1]                                                                          # the worst place among equal scores, of the best cause
    assert place({5: 1, 6: 4})[:3] == [4, 2, 30] and place({5: 1}) == [4, 0, 0, 0, 0, 0]
    assert place(np.array([3, 2, 2, 1.0]), {6})[:3] == [3, 3, 80] and place(np.array([3, 2, 2, 1.0]), {6, 8})[:3] == [2, 0, 0]
    # one better method, four equal ones with one cause: in the first 1/3/5 with chance 0, 2/4, 1; with two causes 1 - (2 * 1) / (4 * 3)
    chance = lambda causes, q: compare.chance({"place": 5, "above": 1, "equal": 4, "causes": causes}, q)
    close([chance(1, 1), chance(1, 3), chance(1, 5), chance(2, 3), chance(2, 2)], [0, 0.5, 1, 5 / 6, 0.5])


if __name__ == "__main__":
    sys.setrecursionlimit(20000)
    tests = [(k, f) for k, f in list(globals().items()) if k.startswith("test_")]
    failed = 0
    for k, f in tests:
        try:
            f()
            print("ok    ", k)
        except Exception as e:
            failed += 1
            import traceback
            print("FAILED", k, "".join(traceback.format_exc().strip().split("\n")[-3:])[-900:])
    print(f"{len(tests) - failed} of {len(tests)}")
    sys.exit(bool(failed))
