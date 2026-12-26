"""The rules of the group's plan on the 711 hard bugs of Defects4J: the cause is in the part of the graph that the log lines reach, or on a way between two log lines; the nearest method first.

between_logs.py TABLES RANKS      TABLES: *.npz of last.py, RANKS: logs10.tsupgl.csv and lines10.tsup.csv of the same run
The graph is ours after the pruning, so the rules get a better graph than the prototype has. Rules in PROTOCOL.md."""

import csv
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "scale")]
import last

NONE = 9                                            # last.around: no way of at most 8 calls


def place(score, y):
    """Worst place among equal scores; 0 is best. No place for a method that the rule leaves out."""
    s = score[y].min() if y.any() else np.inf
    return int((score <= s).sum()) if np.isfinite(s) else 10 ** 6


def main():
    tables, ranks = map(Path, sys.argv[1:3])
    hard = {}
    for name, file in (("ranker with the graph", "logs10.tsupgl"), ("ranker without the graph", "lines10.tsup")):
        rows = {r[0]: r for r in csv.reader(next(ranks.rglob(file + ".csv")).open())}
        hard = {n for n, r in rows.items() if r[1] == "1"}
        last_places = {n: int(rows[n][3]) or 10 ** 6 for n in hard}
        PLACES[name] = last_places
    sizes = {}
    for f in sorted(tables.rglob("*.npz")):
        if f.stem not in hard:
            continue
        z = np.load(f)
        for share in ("10", "30"):
            inside = np.flatnonzero(z["in_logs" + share])
            y, l, g = z["y"][inside], z["l_" + share][inside], z["g_logs" + share][inside][:, 0]
            down, up = l[:, 0], l[:, 1]
            near = np.minimum(down, up)
            rules = {f"reached from the log lines, nearest first, {share} %": np.where(near < NONE, near, np.inf),
                     f"between two log lines, shortest way first, {share} %": np.where((down < NONE) & (up < NONE), down + up, np.inf),
                     f"between two log lines, nearest to the failure first, {share} %": np.where((down < NONE) & (up < NONE), g, np.inf),
                     f"only the distance back from the failing line, {share} %": np.where(g < last.FAR, g, np.inf)}
            for k, s in rules.items():
                PLACES.setdefault(k, {})[f.stem] = place(s, y)
                sizes.setdefault(k, []).append((int(np.isfinite(s).sum()), bool(np.isfinite(s[y]).any())))
    names = sorted(hard)
    print(len(names), "bugs; cause among the first 1, 5, 20; methods that the rule takes (median); the cause is among them")
    for k, v in PLACES.items():
        got = [v.get(n, 10 ** 6) for n in names]
        more = f"{int(np.median([a for a, _ in sizes[k]])):5d}  {sum(b for _, b in sizes[k])}" if k in sizes else ""
        print(f"{k:62s}", *[f"{sum(x <= q for x in got):4d}" for q in (1, 5, 20)], more)
    base = PLACES["ranker with the graph"]
    for k in PLACES:
        if k.endswith("10 %"):
            print(f"ranker with the graph against: {k}, first 5:", last.compare({"a": base, "b": {n: PLACES[k].get(n, 10 ** 6) for n in names}}, "a", "b", names, lambda p: p <= 5))


PLACES = {}
if __name__ == "__main__":
    main()
