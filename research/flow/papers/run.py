"""Run the published methods on the packed bugs of Defects4J, with one known line of the failure, and write the places in the format of last.py.

python run.py rank OUT RECORDS TRACES FIXTURES.zip ...           everything except PRFL
python run.py prfl OUT RECORDS TESTS FIXTURES.zip ...            PRFL and SBEST, and Ochiai and DStar again from the same table of tests
python run.py merge RANKS OUT ...                                one csv per method, for last.py report and compare.py
python run.py corrected NORMAL TABLES OUT                        the tables of last.py with the share of normal runs counted again, see corrected()
python run.py distance RANKS TABLES                              our graph without any training: the methods in the order of their distance, from the tables of last.py

Name of a method: POOL.METHOD[-VARIANT]. POOL: all; lines10, lines30: log lines in 10 or 30 % of the methods, methods whose line is absent are left out; logs10, logs30: what the
pruning of this project leaves; ran: the methods that the failing test ran; tests: the runs of all tests are known. The variants are explained in RULES.md."""

import collections
import csv
import gzip
import json
import os
import sys
import time
from pathlib import Path

os.environ["BENCH_VIEW"] = "line"

import numpy as np
from scipy.sparse import csr_matrix

import bugs
import bench
import bluir
import bm25
import buglocator
import inquest
import pathidea
import prfl
import sbest
import spectrum
import words
from corpus import Corpus, normalized
from javafacts import M_END, M_START
from slicing import Slice


def text_scores(bug, lines):
    """{name: score per method} for the methods that read the report as text. lines: methods with a log line."""
    plain, fields = Corpus(bug.documents), [Corpus(f) for f in bug.fields]
    summary, description = bug.report(False)
    whole = bug.report(True)
    out = {}
    for name, method in (("bm25", bm25), ("buglocator", buglocator)):
        out[name] = method.score(plain, summary + description)
        out[name + "-line"] = method.score(plain, summary)
    out["bluir"] = bluir.score(fields, whole)
    out["bluir-line"] = bluir.score(fields, whole[:1])
    for share, ms in lines.items():
        names = [n for m in ms for n in bug.classes(m)]
        out["bm25-logs", share] = bm25.score(plain, summary + description + [w for n in names for w in words.split(n)])
        out["buglocator-logs", share] = buglocator.score(plain, summary + description + [w for n in names for w in words.split(n)])
        out["bluir-logs", share] = bluir.score(fields, [whole[0], whole[1] + [w for n in names for w in words.split(n, True)]])
    return out


def pathidea_scores(bug, share, own, by_file):
    """own: similarity of every method; by_file: (files, similarity of every file)."""
    snap = bug.x.snap
    present, absent = bug.lines(share)
    trace = [bug.reporter] if bug.reporter is not None else []
    out = {}
    for name, between in (("pathidea", True), ("pathidea-near", False)):
        found, called = pathidea.on_paths(bug.calls, present + trace, absent, between)
        units = {bug.at[m] for m in found | called if m in bug.at}
        logs = {bug.at[m]: v for m, v in pathidea.log_score(trace, present).items() if m in bug.at}
        out[name] = pathidea.final(own, logs, units)
        if between:
            on_path = len(found)
            files, similar = by_file
            place = {f: i for i, f in enumerate(files)}
            logs = pathidea.log_score([snap.m_file[m] for m in trace], [snap.m_file[m] for m in present])
            on = {snap.m_file[m] for m in found} | {f for m in found for f in named_files(bug, m)}
            score = pathidea.final(similar, {place[f]: v for f, v in logs.items() if f in place}, {place[f] for f in on if f in place})
            level = np.unique(score, return_inverse=True)[1]                                    # the file decides, its methods are ordered by their own text
            out["pathidea-files"] = np.array([level[place[snap.m_file[m]]] for m in bug.methods]) + normalized(own) / 2
    return out, on_path


def inquest_scores(bug, share, files, texts, paths, words_of_report, mentioned_words):
    snap = bug.x.snap
    place = {f: i for i, f in enumerate(files)}
    seen = [snap.m_file[m] for m in ([bug.reporter] if bug.reporter is not None else []) + bug.lines(share)[0]]
    mentioned = [place[f] for f in dict.fromkeys(seen) if f in place]
    if not mentioned:
        stems = {}
        for i, f in enumerate(files):
            stems.setdefault(snap.files[f][0].rsplit("/", 1)[-1][:-5], []).append(i)
        mentioned = [i for w in dict.fromkeys(mentioned_words) for i in stems.get(w, ())]
    ranked = inquest.rank_files(mentioned, paths, texts, words_of_report)
    return inquest.score(ranked, [place[snap.m_file[m]] for m in bug.methods], bug.documents, words_of_report)


def named_files(bug, m):
    """Files of the project classes that the code of the method names."""
    memo = bug.__dict__.setdefault("named", {})
    if m not in memo:
        snap = bug.x.snap
        ts = {snap.resolve_type(n, snap.m_type[m]) for n in set(words.lex(bug.code(m))[0]) if n[:1].isupper()}
        memo[m] = {snap.types[t][0] for t in ts if t >= 0}
    return memo[m]


def rank(bug):
    """{name: [methods to choose from, place, letters]}."""
    x, out, spent = bug.x, {}, collections.Counter()
    clock = time.time()

    def lap(what):
        nonlocal clock
        spent[what] += time.time() - clock
        clock = time.time()
    everything, others = set(range(x.snap.n)), getattr(x, "others", set())                      # others: tests of the same class, which did not run
    lines = {share: bug.lines(share) for share in (0, 10, 30)}
    not_run = frozenset(set(bug.methods) - x.ran)
    texts = text_scores(bug, {s: p for s, (p, _) in lines.items() if s})
    summary, description = bug.report(False)
    lap("text")
    own = pathidea.similarity(bug.documents, summary + description)
    files = sorted({x.snap.m_file[m] for m in bug.methods})
    contents = [words.of_code(x.text(f).decode("utf8", "replace")) for f in files]
    paths = [words.of_text(x.snap.files[f][0]) for f in files]
    names = words.NAME.findall(" ".join((bug.message, bug.failing_line, bug.failing_method)))
    by_file = files, pathidea.similarity(contents, summary + description)
    lap("files")
    notes = {}
    for share, (present, absent) in lines.items():
        pool = f"lines{share}" if share else "all"
        for name, score in texts.items():
            if type(name) is str:
                out[f"{pool}.{name}"] = bug.place(score, absent)
            elif name[1] == share:
                out[f"{pool}.{name[0]}"] = bug.place(score, absent)
        scores, notes[pool] = pathidea_scores(bug, share, own, by_file)
        for name, score in scores.items():
            out[f"{pool}.{name}"] = bug.place(score, absent)
        out[f"{pool}.inquest"] = bug.place(inquest_scores(bug, share, files, contents, paths, summary + description, names), absent)
        lap("pathidea")
        slices(bug, pool, out, everything - absent - others, absent)
        lap("slices")
        if share:
            kept = bench.pruned(x, share)
            slices(bug, f"logs{share}", out, kept | x.seen | x.tests | x.parts, set(bug.methods) - kept)
            lap("pruned")
    for name in ("bm25", "buglocator", "bluir"):
        out["ran." + name] = bug.place(texts[name], not_run)
    slices(bug, "ran", out, x.ran | x.seen | x.tests | x.parts, not_run)
    ef, ep, nf, np_ = bug.spectrum
    out["tests.ochiai"] = bug.place(spectrum.ochiai(ef, ep, nf))
    out["tests.dstar"] = bug.place(spectrum.dstar(ef, ep, nf))
    lap("runs")
    return out, dict(lines={s: len(p) for s, (p, _) in lines.items()}, path=notes, ordered=sum(m in bug.first_run for m in lines[10][0]),
                     spent={k: round(v, 1) for k, v in spent.items()})


def slices(bug, pool, out, only, absent):
    x = bug.x
    for name, kind in (("slice", "full"), ("thin", "thin"), ("thin-wider", "wider")):
        s = Slice(x.graph, kind, only, x.barred)
        out[f"{pool}.{name}"] = bug.place(s.run(x.starts), absent)
        out[f"{pool}.{name}-queue"] = bug.place(s.queue(), absent)


def tables(bug, tests):
    """(failing tests x methods, passing tests x methods) from the file of coverage/collect_tests.py."""
    where = [bug.recorded(*m) for m in json.loads(str(tests["methods"]))]

    def table(starts, items):
        rows = np.repeat(np.arange(len(starts) - 1), np.diff(starts))
        columns = np.array([-1 if m is None else bug.at[m] for m in where], int)[items]
        good = columns >= 0
        t = csr_matrix((np.ones(good.sum()), (rows[good], columns[good])), shape=(len(starts) - 1, len(bug.methods)))
        t.sum_duplicates()
        t.data[:] = 1
        return t
    return table(tests["fail_starts"], tests["fail_items"]), table(tests["starts"], tests["items"])


def by_tests(bug, tests):
    failing, passing = tables(bug, tests)
    calls = bug.call_table
    ef, ep = np.asarray(failing.sum(0)).ravel(), np.asarray(passing.sum(0)).ravel()
    out = {}
    for name, formula in (("ochiai", spectrum.ochiai), ("dstar", spectrum.dstar)):
        plain, better = formula(ef, ep, failing.shape[0] - ef), prfl.score(failing, passing, calls, formula)
        out[f"tests.{name}-table"] = bug.place(plain)
        out[f"tests.prfl-{name}"] = bug.place(better)
        for label, score in ((name, plain), ("prfl-" + name, better)):
            out[f"middle.{label}"] = middle(bug, score)
    observed = [bug.at[bug.reporter]] if bug.reporter in bug.at else []
    length = [bug.x.snap.m(m)[M_END] - bug.x.snap.m(m)[M_START] + 1 for m in bug.methods]
    for share in (0, 10, 30):
        present, absent = bug.lines(share)
        out[f"lines{share}.sbest" if share else "all.sbest"] = bug.place(sbest.score(passing, set(observed) | {bug.at[m] for m in present}, length, observed), absent)
    old = bug.spectrum
    return out, dict(failing=failing.shape[0], passing=passing.shape[0], differ=int((np.abs(old[1] - ep) > 0).sum()), covered=int((ep > 0).sum()), recorded=int((old[1] > 0).sum()),
                     passing_before=int(bug.record["tests_run"]))


def middle(bug, score):
    """The place as the authors of PRFL count it: the middle one among equal scores. Only for the comparison with the figures of the paper."""
    best = score[bug.truth].max(initial=0)
    n = int((score > best).sum() + ((score == best).sum() - 1) / 2 + 1) if best > 0 else 0
    return [len(score), n, 0]


def work(command, out, records, extra, zips):
    sys.setrecursionlimit(20000)
    store = bench.Store(zips, 10 ** 9)
    store.fresh()
    named = lambda folder, end: {f.name[:-len(end)]: f for f in sorted(Path(folder).rglob("*" + end))}
    records, extra = named(records, ".json.gz"), named(extra, ".json.gz" if command == "rank" else ".npz")
    read = lambda f: json.load(gzip.open(f, "rt"))
    names = sorted(n for n in store.bugs if n in records and (command == "rank" or n in extra))

    def one(name):
        t0 = time.time()
        x = bench.opened(store, name)
        bug = bugs.Bug(x, read(records[name]), read(extra[name]) if command == "rank" and name in extra else None)
        got, notes = rank(bug) if command == "rank" else by_tests(bug, np.load(extra[name]))
        print(name, "took", round(time.time() - t0, 1), "s", notes, flush=True)
        if command == "prfl":
            Path("normal").mkdir(exist_ok=True)
            _, ep, _, np_ = bug.spectrum
            np.savez_compressed(f"normal/{name}.npz", share=ep / np.maximum(1, ep + np_), y=bug.truth)
        Path(out, name + ".json").write_text(json.dumps({"name": name, "hard": int(x.hard), "kind": bug.kind, "places": got, "notes": notes}))
        return [name]                                                          # a string would mean a failure to bench.split
    Path(out).mkdir(parents=True, exist_ok=True)
    bench.split(names, int(os.environ.get("BENCH_JOBS", os.cpu_count())), one)
    done = {f.stem for f in Path(out).glob("*.json")}
    print(len(done), "of", len(store.bugs), "bugs; without a result:", *sorted(set(store.bugs) - done))
    if len(done) < 0.97 * len(store.bugs):
        sys.exit("too many bugs without a result")


def merge(folder, sources):
    rows = collections.defaultdict(dict)                                                          # a later run replaces an earlier one
    for f in [f for s in sources for f in sorted(Path(s).rglob("*-*.json"))]:                  # Project-number.json
        r = json.loads(f.read_text())
        for name, (n, place, read, *ties) in r["places"].items():
            rows[name][r["name"]] = [r["name"], r["hard"], n, place, read, *r["kind"], *ties]                         # last.py does not read the last three
    Path(folder).mkdir(parents=True, exist_ok=True)
    for name, r in rows.items():
        with open(Path(folder) / f"{name}.csv", "w") as h:
            csv.writer(h).writerows(sorted(r.values()))
        print(name, len(r))


def distance(folder, tables):
    Path("distance").mkdir(exist_ok=True)
    for f in sorted(Path(tables).rglob("*.npz")):
        z, places = np.load(f), {}
        for pool in ("all", "logs10", "logs30", "ran"):
            inside = z["in_" + pool]
            cost = np.where(inside, z["g_" + pool][:, :2].min(1), np.inf)
            cost[cost >= 40] = np.inf                                             # last.FAR: not on the walk
            best = cost[z["y"]].min(initial=np.inf)
            before, equal = cost <= best, cost == best
            places[pool + ".distance"] = [int(inside.sum()), int(before.sum()), int(z["size"][before].sum()), int((cost < best).sum()), int(equal.sum()), int((equal & z["y"]).sum())
                                          ] if best < np.inf else [int(inside.sum()), 0, 0, 0, 0, 0]
        Path("distance", f.stem + ".json").write_text(json.dumps(
            {"name": f.stem, "hard": int(z["hard"]), "kind": [int(z[k]) for k in ("far", "field", "production", "other")], "places": places}))
    merge(folder, ["distance"])


def corrected(normal, tables, out):
    """last.table subtracts the failing tests from the number of tests that run a method, but collect.py had taken them out of the suite before it counted. So a method that few passing
    tests run looks as if none did. Here the share is counted from the passing tests alone; everything else in the tables stays."""
    new = {f.stem: f for f in Path(normal).rglob("*.npz")}
    Path(out).mkdir(parents=True, exist_ok=True)
    changed = other = 0
    for f in sorted(Path(tables).rglob("*.npz")):
        z = dict(np.load(f))
        w = np.load(new[f.stem]) if f.stem in new else None
        if w is None or len(w["y"]) != len(z["y"]) or (w["y"] != z["y"]).any():
            other += 1
        else:
            n = np.stack([w["share"], np.log2(1 + 1000 * w["share"])], 1).astype(np.float32)
            changed += bool(np.abs(n[:, 0] - z["n"][:, 0]).max(initial=0) > 1e-4)
            z["n"] = n
        np.savez_compressed(Path(out) / f.name, **z)
    print("tables with another share", changed, "left as they were because the methods differ or there is no record", other)


if __name__ == "__main__":
    command, first, *rest = sys.argv[1:]
    if command == "merge":
        merge(first, rest)
    elif command == "corrected":
        corrected(first, *rest)
    elif command == "distance":
        distance(first, *rest)
    else:
        work(command, first, rest[0], rest[1], rest[2:])
