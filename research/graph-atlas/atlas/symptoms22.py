"""Complete distant orders with fixed symptom strengths and frequency controls."""
from hashlib import sha256

import numpy as np

from whole.constraints42 import evidence_vector, query, scores

ARMS = ("contract", "rotated", "specific", "commonShift", "common")


def rank(base, marks, shifted):
    n = len(base)
    if base.dtype.kind != "i" or marks.dtype.kind != "i" or shifted.dtype.kind != "i":
        raise ValueError("integer arrays required")
    original = scores(base, marks, shifted)
    wide = (n + 5) * n * 16 > 2**53
    offset = base.astype(object if wide else np.int64) + 5
    scale = np.array([16, 8, 4, 2, 1], dtype=np.int64)
    counts = np.bincount(marks, minlength=5)[::-1].cumsum()[::-1]
    weight = np.array([n, *([counts[1]] * 4)], dtype=np.int64)

    def common(level):
        return -offset * weight[level] * scale[level]

    result = {
        "contract": original["contract"],
        "rotated": original["rotated"],
        "specific": -offset * counts[marks],
        "commonShift": common(shifted),
        "common": common(marks),
    }
    if wide:
        return {key: np.unique(value, return_inverse=True)[1] for key, value in result.items()}
    return result


def predict(rows, files, record, base, direct):
    evidence = query((record["logs"], record["headers"], []))
    marks, shifted, invalid, scanned = evidence_vector(rows, direct, files, evidence)
    orders = rank(base, marks, shifted)
    assert tuple(orders) == ARMS and 0 <= scanned + invalid <= direct
    digest = sha256(marks.tobytes() + shifted.tobytes()).hexdigest()
    stats = (len(evidence[0]), int(np.count_nonzero(marks)), scanned, invalid, digest)
    return orders, stats
