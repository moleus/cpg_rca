"""Small star controls. Linux fork shares imports, but no parse, with each fresh child."""
import json
import os
from pathlib import Path
from statistics import median
import sys

from fixtures import star, write
from measure import snapshot, timed_load, versions


def child(mode, size):
    sys.path.insert(0, str(Path(mode).resolve()))
    import builder
    path = Path("samples", str(size), "export.dot")
    g, first = timed_load(builder.load_cpg, path)
    h, again = timed_load(builder.load_cpg, path)
    assert g is not None and h is not None and snapshot(g) == snapshot(h)
    assert len(g) == size + 1 and g.number_of_edges() == size
    Path("trial.local").write_text(json.dumps([first["wall_ns"], again["wall_ns"], snapshot(g)]))


def trial(mode, size):
    # Only the child reads the graph. The single-threaded parent waits.
    pid = os.fork()
    if pid == 0:
        try:
            child(mode, size)
        except BaseException:
            import traceback
            traceback.print_exc()
            os._exit(1)
        os._exit(0)
    assert os.waitpid(pid, 0) == (pid, 0)
    return json.loads(Path("trial.local").read_text())


def series(size, count=8):
    results = {"base": [], "guard": []}
    for i in range(count):
        for v in (("base", "guard") if i % 2 == 0 else ("guard", "base")):
            results[v].append(trial(v, size))
    ref = results["base"][0][2]
    assert all(t[2] == ref for group in results.values() for t in group)
    data = {"pairs": count}
    for i, stage in enumerate(("first", "repeat")):
        a, b = [[t[i] / 1e6 for t in group] for group in results.values()]
        delta = [y - x for x, y in zip(a, b)]
        data[stage + "_ms"] = dict(base=round(median(a), 4), guard=round(median(b), 4),
                                   median_delta=round(median(delta), 4),
                                   lower_guard=sum(d < 0 for d in delta))
    return data


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    assert len(os.sched_getaffinity(0)) == 1 and os.environ["PYTHONHASHSEED"] == "0"
    assert versions() == ["4.0.1", "3.3.2", "3.6.1"]
    import pydot.dot_parser
    for n in (0, 3):
        write("samples", str(n), star(n))
    assert "builder" not in sys.modules
    report = {str(n): series(n) for n in (0, 1, 2, 3, 4, 8, 16, 32, 64, 128)}
    print(json.dumps(report, indent=2))
