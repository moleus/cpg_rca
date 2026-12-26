"""Which methods every single test executes: PRFL needs this table, the records of the earlier runs have only the number of tests per method.

python collect_tests.py --recorder DIR --shard 0 --shards 12 --out out      (needs D4J_HOME and AGENT_DIR)

DIR has collect.py of the branch research/rca-runtime-2026-12-24, its agent is built with recorder.patch. As in collect.py, the failing tests of the bug are taken out of the
suite and run alone. One file per bug: methods [file, first line, name]; for passing and for failing tests the executed methods as a sparse table (starts, items).
"""

import argparse
import glob
import json
import os
import shutil
import sys
import tempfile
import time
import traceback
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

FAILING = 10        # as in collect.py


def rows_of(folder, place):
    """Executed methods of every test, from the dumps of all machines that ran tests. place: runtime method -> source method."""
    rows, everything = [], set()
    dumps = [Path(p).read_text(errors="replace").split("\n") for p in glob.glob(f"{folder}/*.tsv")]
    for lines in [x for x in dumps if x[0] != "T\t0"] or dumps:
        keys = {}
        for line in lines:
            p = line.split("\t")
            if p[0] == "N":
                keys[int(p[1])] = place.get(p[2])
                everything.add(place.get(p[2]))
            elif p[0] == "V":
                rows.append(sorted({keys.get(int(i)) for i in p[2].split(",") if i} - {None}))
    return rows, sorted(everything - {None})


def sparse(rows):
    return np.cumsum([0] + [len(r) for r in rows]).astype(np.int64), np.array([i for r in rows for i in r], np.int32)


def collect(C, name, out):
    started = time.time()
    project, bug = name.rsplit("-", 1)
    scratch = Path(tempfile.mkdtemp(prefix=name + "-"))
    work = scratch / "work"
    try:
        code, log = C.d4j(["checkout", "-p", project, "-v", bug + "b", "-w", str(work)])
        if code:
            raise RuntimeError("checkout: " + log[-2000:])
        src_dir, test_dir = work / C.export(work, "dir.src.classes"), work / C.export(work, "dir.src.tests")
        triggers = [t for t in C.export(work, "tests.trigger").split("\n") if t]
        src, tests = C.Sources(src_dir), C.Sources(test_dir)
        methods, by_file = C.method_table(src)
        if project == "JacksonDatabind":
            C.disambiguate_module(work)
        if project == "Closure":
            C.keep_line_numbers(work)
        code, log = C.d4j(["compile", "-w", str(work)])
        if code:
            raise RuntimeError("compile: " + log[-2000:])
        bin_dir, bin_tests = work / C.export(work, "dir.bin.classes"), work / C.export(work, "dir.bin.tests")
        index = C.Bytecode([bin_tests, bin_dir], scratch)
        place = {k: index.source_id(k, methods, by_file) for k in index.methods if index.classes.get(k.split(" ")[0], (0, 0, 0, 0))[3] == 1}
        conf = scratch / "conf"
        conf.mkdir()
        (conf / "prod").write_text("\n".join(sorted(src.top_level())))
        (conf / "test").write_text("\n".join(tests.top_level()))
        (conf / "targets").write_text("rows")                      # any text here makes the recorder keep the methods of the running test
        (conf / "skip").write_text("\n".join(sorted({f"{tests.declaring(*t.split('::')) or t.split('::')[0]}.{t.split('::')[1]}" for t in triggers})))
        env = dict(os.environ, JAVA_TOOL_OPTIONS=f"-javaagent:{C.AGENT / 'agent.jar'}={conf}")

        def run(label, *args, timeout):
            folder = scratch / label
            folder.mkdir()
            (conf / "out").write_text(str(folder))
            C.d4j(["test", "-w", str(work), *args], timeout=timeout, env=env)
            return rows_of(folder, place)
        passing, _ = run("suite", timeout=2700)
        (conf / "skip").write_text("")
        failing = [run(f"failing{i}", "-t", t, timeout=600)[1] for i, t in enumerate(triggers[:FAILING])]
        starts, items = sparse(passing)
        fail_starts, fail_items = sparse(failing)
        used = np.unique(np.concatenate([items, fail_items]))
        np.savez_compressed(Path(out) / f"{name}.npz", methods=json.dumps([[methods[i]["file"], methods[i]["start"], methods[i]["name"]] for i in used.tolist()]),
                            starts=starts, items=np.searchsorted(used, items).astype(np.uint16 if len(used) < 65536 else np.int32),
                            fail_starts=fail_starts, fail_items=np.searchsorted(used, fail_items).astype(np.int32), triggers=json.dumps(triggers))
        print(name, "tests", len(passing), "failing", [len(f) for f in failing], "methods", len(used), "pairs", len(items), round(time.time() - started), "s", flush=True)
    except Exception:
        print("FAILED", name, traceback.format_exc()[-1500:], flush=True)
    finally:
        shutil.rmtree(scratch, ignore_errors=True)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--recorder", type=Path, required=True)
    p.add_argument("--shard", type=int, default=0)
    p.add_argument("--shards", type=int, default=1)
    p.add_argument("--bugs", default="")
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--budget-minutes", type=int, default=150)
    a = p.parse_args()
    sys.path.insert(0, str(a.recorder))
    import collect as C
    a.out.mkdir(parents=True, exist_ok=True)
    names = a.bugs.split() or list(json.loads((Path(__file__).parents[2] / "D4J.json").read_text()))
    end = time.time() + 60 * a.budget_minutes

    def one(name):
        if time.time() < end:
            collect(C, name, a.out)
        else:
            print("FAILED", name, "out of time", flush=True)
    with ThreadPoolExecutor(2) as pool:
        list(pool.map(one, names[a.shard::a.shards]))


if __name__ == "__main__":
    main()
