"""Descriptive post-outcome audit only. No ranking or sample changes."""
from collections import Counter, defaultdict
from pathlib import Path
import json

import numpy as np
from inputs import TMP, sha, PINS
from freeze import Cache, files_at
import javafacts as J
from graph import draw, subseed


def keys(graph):
    keys = [(graph.path(i), graph.binary(graph.m_type[i]), graph.m(i)[J.M_NAME],
             graph.m(i)[J.M_PARAMS]) for i in range(graph.n)]
    count = Counter(keys)
    return [k if count[k] == 1 else None for k in keys]


def arc_sets(r, name, cache, labels):
    src, _ = files_at(name, r["snap"])
    cache.trim(src)
    cache.load(name, src)
    g = cache.build(src)
    edges = np.column_stack((g.src, g.dst)).astype(np.int32)
    assert (g.n, len(edges)) == (r["vertices"], r["arcs"])
    ids = np.asarray([labels.setdefault(key, len(labels)) if key is not None else -1
                      for key in keys(g)], dtype=np.int64)
    assert len(labels) < 2**31
    with np.load(TMP / r["file"], allow_pickle=False) as a:
        _, audit, dst = draw(g.n, edges, [a["anchors"]], subseed(1, r["graph"]), debug=True)
        assert np.array_equal(audit, a["audit"])
    x = ids[g.src]
    out = []
    for col in [g.dst, *dst]:
        y = ids[col]
        ok = (x >= 0) & (y >= 0)
        arcs = x[ok] * (1 << 32) + y[ok]
        assert len(np.unique(arcs)) == len(arcs)
        out.append(arcs)
    return out


def overlaps(rows, name):
    labels, cache = {}, Cache()
    totals = np.zeros((400, 2), dtype=np.int64)
    prev, observed = None, []
    for r in rows:
        cur = arc_sets(r, name, cache, labels)
        if prev is not None:
            for i, (a, b) in enumerate(zip(prev, cur)):
                common = len(np.intersect1d(a, b, assume_unique=True))
                union = len(a) + len(b) - common
                assert union > 0
                totals[i] += [common, union]
                if not i:
                    observed.append(common / union)
        prev = cur
    js = totals[:, 0] / totals[:, 1]
    return dict(pairs=len(observed), min_observed=min(observed), max_observed=max(observed),
                intersections=int(totals[0, 0]), unions=int(totals[0, 1]),
                observed=float(js[0]), mean_null=float(js[1:].mean()),
                min_null=float(js[1:].min()), max_null=float(js[1:].max()))


def main():
    raw = (TMP / "seal.json").read_bytes()
    assert sha(raw) == json.loads(Path("seal.json").read_bytes())["seal"]
    records = json.loads(raw)["rows"]
    paired = json.loads((TMP / "paired.json").read_bytes())["5"]
    indices = {r["graph"] for r in paired}
    by_name = defaultdict(list)
    for r in records:
        if r["graph"] in indices:
            by_name[r["name"]].append(r)
            indices.remove(r["graph"])
    assert not indices
    result = {p: overlaps(by_name[p], p) for p in PINS if len(by_name[p]) >= 2}
    transitions = sorted([r["best"][:3] for r in paired if (r["best"][1] <= 10) != (r["best"][2] <= 10)])
    out = dict(post_hoc=True, Jaccard=result, M5_T_D_G_for_discordant_D_G_Top10=transitions)
    Path("results/persistence.json").write_text(json.dumps(out, indent=2, allow_nan=False)+"\n")


if __name__ == "__main__":
    main()
