"""Count methods an observation cannot distinguish, retaining multiplicity."""

import numpy as np

from whole.choice import FIELDS, HEADER

PROFILES = ("called", "reached", "flow", "views", "location", "file", "registered", "initialized")
ORDERS = ("distinct", "distinct_data", "distinct_remote")


def multiplicity(x):
    x = np.ascontiguousarray(x, dtype="<i4")
    if x.ndim != 2 or not x.size:
        raise ValueError("matrix required")
    codes = x.view(f"V{x.shape[1] * x.itemsize}").ravel()
    _, index, n = np.unique(codes, return_inverse=True, return_counts=True)
    return n[index.ravel()].astype("<i4")


def signatures(rows, depth, baselines):
    n = len(rows)
    assert len(HEADER) == 25 and FIELDS[0] == "role"
    assert tuple(baselines) == PROFILES[-2:]
    assert depth.shape == (n,) and all(len(r) == len(HEADER) for r in rows)
    files = {}
    coordinates = []
    for r in rows:
        path, tail = r[2].rsplit(":", 1)
        lo, hi = map(int, tail.split(" ", 1)[0].split("-"))
        coordinates.append((max(1, hi - lo + 1), files.setdefault(path, len(files))))
    loc = np.asarray(coordinates, dtype="<i4")
    graph = np.asarray([r[5:] for r in rows], dtype="<i4")
    active = np.asarray([(r[1].isdigit(), r[3] == "1") for r in rows], dtype="<i4")
    called = np.column_stack((active, graph[:, 10], depth))
    reached = np.column_stack((called, graph[:, 11:17]))
    flow = np.column_stack((called, graph[:, 11:]))
    views = np.column_stack((called, graph))
    location = np.column_stack((views, loc[:, 0]))
    file = np.column_stack((location, loc[:, 1]))
    matrices = [called, reached, flow, views, location, file]
    matrices.extend(np.column_stack((views, v)) for v in baselines.values())
    counts = np.asarray([multiplicity(m) for m in matrices], dtype="<i4")
    assert counts.shape == (len(PROFILES), n)
    assert (counts[1:6] <= counts[:5]).all() and (counts[6:] <= counts[3]).all()
    return counts


def contrast(base, sizes, eligible, depth, data):
    n = len(base)
    if sizes.shape != (n,) or not np.all((sizes > 0) & (sizes <= n)):
        raise ValueError("wrong class sizes")
    supported = eligible & ((depth > 0) | data)
    remote = eligible & ((depth < 0) | (depth >= 3))
    cost = np.ceil(np.log2(sizes)).astype(np.int64)
    maximum = int(n - 1).bit_length()
    rank = base.astype(np.int64)

    def adjust(mask):
        penalty = 4 + np.where(mask, cost, maximum)
        return -(rank * penalty * (n + 1) + rank)

    return dict(zip(ORDERS, (adjust(supported), adjust(eligible & data), adjust(remote & supported)), strict=True))
