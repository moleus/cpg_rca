"""Non-timed parallel reads, in separate interpreter invocations from all benchmarks."""
from collections import Counter
import concurrent.futures as cf
from contextlib import nullcontext
import json
import multiprocessing as mp
from pathlib import Path
import sys
import threading
import traceback

from measure import snapshot

WORKERS = 4
SAME = "order"
MIXED = ("quoted", "table", "nested2", "mixed", "continued", "order", "picnic", "unicode")
ROUNDS = 1 + 3 * len(MIXED)


def initialize(mode, barrier, locked):
    global builder, expected, sync, lock
    sys.path.insert(0, str(Path(mode).resolve()))
    import builder
    sync = barrier
    lock = threading.Lock() if locked else nullcontext()
    checks = json.loads(Path("base-pinned.local").read_text())
    expected = {key: checks[key][0] for key in MIXED}
    for ref in expected.values():
        assert "nodes" in ref


def read(worker):
    outcomes = Counter()
    recorded = False
    for r in range(ROUNDS):
        name = SAME if r == 0 else MIXED[(r - 1 + worker) % len(MIXED)]
        path = Path("samples", name, "export.dot")
        sync.wait(timeout=120)
        try:
            with lock:
                g = builder.load_cpg(path)
            val = snapshot(g)
            passed = all(expected[name][k] == v for k, v in val.items())
            status = "match" if passed else "graph_difference"
        except Exception as exc:
            status = type(exc).__name__
            if not recorded and sys.argv[2] in ("repeat", "warm"):
                Path(f"{sys.argv[1]}-{sys.argv[2]}-{worker}.trace").write_text(traceback.format_exc())
                recorded = True
        outcomes["cold" if r == 0 else "mixed", status] += 1
    return outcomes


def run(mode, kind):
    if kind == "process":
        ctx = mp.get_context("spawn")
        barrier = ctx.Barrier(WORKERS)
        pool = cf.ProcessPoolExecutor(WORKERS, mp_context=ctx, initializer=initialize,
                                      initargs=(mode, barrier, False))
    else:
        initialize(mode, threading.Barrier(WORKERS), kind == "locked")
        if kind == "warm":
            # Compare a separate pool after one successful serial parse.
            first = snapshot(builder.load_cpg(Path("samples", SAME, "export.dot")))
            assert all(expected[SAME][k] == v for k, v in first.items())
        pool = cf.ThreadPoolExecutor(WORKERS)
    with pool:
        counts = sum(pool.map(read, range(WORKERS)), Counter())
    assert sum(counts.values()) == WORKERS * ROUNDS
    result = {k: {s: n for (group, s), n in counts.items() if k == group}
              for k in ("cold", "mixed")}
    if kind == "warm":
        result["after_serial"] = result.pop("cold")
    if mode == "guard" and kind != "process":
        result["grammar_cache_misses"] = builder._dot_grammar.cache_info().misses
    path = Path(f"parallel-{kind}-{mode}.json")
    path.write_text(json.dumps(result, indent=2) + "\n")
    print(mode, kind, result, flush=True)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    run(*sys.argv[1:])
