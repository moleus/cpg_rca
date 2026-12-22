"""Cross-fit a residual correction with one Newton step per training complement."""

from dataclasses import dataclass

import numpy as np

from whole.path_mass import worst

STRUCTURE = ("mapped", "production", "root", "disconnected", "direct", "two", "three",
             "four_plus", "near_peer", "root_peer", "rare_depth", "isolated_group",
             "short", "long", "constructor")
FLOW = ("received", "deep_only", "near_data", "later_data", "earlier_than_call",
        "data_only", "unique_receiver", "receiver_peer", "shorter_data_peer",
        "far_writer", "far_supplier", "far_literal", "far_received_writer",
        "far_peer_writer", "far_peer_receiver", "routed_peer")
NAMES = STRUCTURE + FLOW
FITS = ("difficult", "structure", "flow", "all_reports", "placebo")
ARMS = ("base", "remote", *FITS)


def describe(rows, distance):
    n = len(rows)
    d, wide = distance
    if n == 0 or not 0 < len(d) <= n or len(d) != len(wide):
        raise ValueError("graph rows")
    depth = np.full(n, -1, dtype=np.int32)
    depth[:len(d)] = d
    files, shapes = {}, []
    for row in rows:
        path, tail = row[2].rsplit(":", 1)
        span, method = tail.split(" ", 1)
        lo, hi = map(int, span.split("-"))
        shapes.append((files.setdefault(path, len(files)), hi - lo + 1,
                       method == path.rsplit("/", 1)[-1][:-5]))
    file, span, ctor = np.array(shapes).T
    mapped = np.arange(n) < len(d)
    prod = np.array([r[3] == "1" for r in rows])
    role, _, local, _, receiver, _, _, store, supply, literal = np.array(
        [r[15:25] for r in rows], dtype=np.int32).T
    if not np.array_equal(receiver[mapped], wide):
        raise ValueError("receiver mismatch")
    root, data = role != 0, mapped & (receiver > 0)
    missing = mapped & (depth == -1)
    near = mapped & (depth > 0) & (depth <= 2)
    far = mapped & prod & ~root & ~near

    def other(mask):
        return np.bincount(file[mask], minlength=len(files))[file] > mask.astype(int)

    best = np.full(len(files), np.iinfo(np.int32).max)
    np.minimum.at(best, file[data], receiver[data])
    peer, wrote = other(data), store > 0
    siblings = np.column_stack([other(mask) for mask in (missing, near, depth >= 3)])
    isolated = (missing & ~siblings[:, 0]) | (near & ~siblings[:, 1]) | ((depth >= 3) & ~siblings[:, 2])
    groups = np.stack((file, depth), axis=1)
    _, index, counts = np.unique(groups, axis=0, return_inverse=True, return_counts=True)
    rare = mapped & (counts[index.ravel()] == 1)
    values = (mapped, prod, root, missing, depth == 1, depth == 2, depth == 3, depth >= 4,
              other(near), other(root), rare, isolated, span <= 5, span >= 30, ctor,
              data, data & (local <= 0), data & (receiver <= 3), data & (receiver > 24),
              data & (receiver < depth), missing & data, data & ~peer, peer,
              data & (best[file] < receiver), far & wrote, far & (supply > 0), far & (literal > 0),
              far & data & wrote, far & other(wrote), far & peer, missing & other(data & near))
    result = np.column_stack(values).astype(np.uint8)
    if result.shape != (n, len(NAMES)):
        raise ValueError("feature schema")
    return result


@dataclass(frozen=True)
class Stats:
    repo: str
    difficult: bool
    gradient: np.ndarray
    placebo: np.ndarray
    curvature: np.ndarray


def offset(remote):
    if remote.ndim != 1 or remote.dtype.kind != "i" or not len(remote) or not np.array_equal(worst(-remote), remote):
        raise ValueError("worst ranks")
    return -np.log(5.0 + remote)


def statistics(repo, difficult, features, remote, targets):
    if not repo or features.shape != (len(remote), len(NAMES)):
        raise ValueError("training inputs")
    indices = np.asarray(targets)
    if (indices.ndim != 1 or not indices.size or indices.dtype.kind != "i" or
            len(np.unique(indices)) != len(indices) or np.any((indices < 0) | (indices >= len(remote)))):
        raise ValueError("targets")
    p = np.exp(offset(remote))
    p /= p.sum()
    x = features.astype(float)
    mean = p @ x
    covariance = (x.T * p) @ x - np.outer(mean, mean)
    shift = (indices + len(remote) // 2) % len(remote)
    return Stats(repo, difficult, x[indices].mean(axis=0) - mean,
                 x[shift].mean(axis=0) - mean, covariance)


def fit(training, held_out, arm):
    if arm not in FITS or not held_out:
        raise ValueError("fold")
    keep = sorted(k for k, s in training.items() if s.repo != held_out and
                  (arm == "all_reports" or s.difficult))
    if not keep:
        raise ValueError("empty complement")
    group = [training[k] for k in keep]
    mask = np.ones(len(NAMES), dtype=bool)
    if arm == "structure":
        mask[len(STRUCTURE):] = False
    if arm == "flow":
        mask[:len(STRUCTURE)] = False
    h = np.mean([s.curvature for s in group], axis=0)
    g = np.mean([s.placebo if arm == "placebo" else s.gradient for s in group], axis=0)
    weights = np.zeros(len(NAMES))
    weights[mask] = np.linalg.solve(h[np.ix_(mask, mask)] + 0.05 * np.eye(mask.sum()), g[mask])
    if not np.all(np.isfinite(weights)):
        raise ValueError("nonfinite coefficients")
    return keep, weights


def adjust(features, remote, weights):
    if features.shape != (len(remote), len(NAMES)) or weights.shape != (len(NAMES),):
        raise ValueError("prediction inputs")
    score = offset(remote) + features @ weights
    if not np.isfinite(score).all():
        raise ValueError("nonfinite predictions")
    return score
