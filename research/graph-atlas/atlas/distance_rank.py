"""Rank whole inventories from frozen priorities and graph measurements."""

import numpy as np

from whole.path_mass import worst

ARMS = ("base", "eligible", "remote", "connected", "unreached", "protected", "layers",
        "shuffled", "data_first", "writer", "argument")


def score(base, eligible, depth, receiver, stored, supplied, seed):
    base = np.asarray(base)
    eligible = np.asarray(eligible)
    depth = np.asarray(depth)
    flags = [np.asarray(v) for v in (receiver, stored, supplied)]
    if not base.size or base.ndim != 1 or base.dtype.kind != "i":
        raise ValueError("signed ranks")
    if np.any((base <= 0) | (base > len(base))) or not np.array_equal(worst(-base), base):
        raise ValueError("pessimistic ranks")
    if any(v.shape != base.shape or v.dtype != bool for v in [eligible, *flags]):
        raise ValueError("invalid mask")
    if depth.shape != base.shape or depth.dtype.kind != "i" or np.any((depth < -1) | (depth == 0)):
        raise ValueError("invalid distance")
    data, store, supply = flags
    if np.any(supply & ~store):
        raise ValueError("supply without storage")
    priority = -base.astype(np.int64)
    size = len(base)
    connected = eligible & (depth >= 3)
    unreached = eligible & (depth == -1)
    remote = connected | unreached
    permuted = remote.copy()
    permuted[eligible] = np.random.default_rng(seed).permutation(remote[eligible])

    def tier(first, second=False):
        return priority + size * (first.astype(np.int64) + (first & second).astype(np.int64))

    protected = tier(remote)
    fixed = base <= 5
    protected[fixed] = priority[fixed] + 2 * size
    layers = priority.copy()
    bands = (connected & (depth == 3), connected & (depth == 4), connected & (depth > 4), unreached)
    for band in bands:
        layers[band] = (size + 1 - worst(priority[band])) * (size + 1) + priority[band]
    results = (
        priority, tier(eligible), tier(remote), tier(connected), tier(unreached), protected, layers,
        tier(permuted), tier(remote, data), tier(remote, store), tier(remote, supply),
    )
    return dict(zip(ARMS, results, strict=True))
