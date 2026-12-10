"""Frozen controls for the effect of trace edges on service ranking.

Each scorer returns one channel. It does not read incident labels.
The legacy RPC score remains in edge_transition_ablation.py.

Target relabeling tests identity alignment. It preserves each caller's
weighted degree and the target degree multiset. It does not preserve the
degree of each named target. It is not a null model with fixed marginals.
"""

from collections import Counter, defaultdict
from fractions import Fraction
import math
import operator
import random


PERMUTATION_SEEDS = tuple(range(20))


def _windows(windows):
    if len(windows) != 2:
        raise ValueError('Two observation windows are required.')
    clean = []
    for window in windows:
        counts = Counter()
        for edge, count in (window or {}).items():
            if not isinstance(edge, tuple) or len(edge) != 2:
                raise ValueError('Each edge must contain a caller and a target.')
            if not all(isinstance(name, str) and name for name in edge):
                raise ValueError('Service names must be nonempty strings.')
            try:
                count = operator.index(count)
            except TypeError as error:
                raise ValueError('Edge counts must be integers.') from error
            if count < 0:
                raise ValueError('Edge counts must not be negative.')
            if count:
                counts[edge] = count
        clean.append(counts)
    return clean


def observation_status(windows, observed=None):
    """Separate missing evidence from a verified zero-count window.

    With no flags, a wholly empty window is not verified. Set both flags
    to True only when the collector was observed during both windows.
    A missing input (None) is always unavailable, even with a True flag.
    """
    counts = _windows(windows)
    if observed is not None and (len(observed) != 2 or
                                 any(type(flag) is not bool for flag in observed)):
        raise ValueError('Observation flags must contain two booleans.')
    if any(window is None for window in windows):
        reason = 'missing_window'
    elif observed is not None and not all(observed):
        reason = 'unobserved_window'
    elif observed is None and not all(counts):
        reason = 'empty_window_not_verified'
    else:
        return {'status': 'EVALUABLE', 'reason': 'observed'}
    return {'status': 'NOT_EVALUABLE', 'reason': reason}


def _observed_windows(windows, observed):
    counts = _windows(windows)
    if observation_status(windows, observed)['status'] != 'EVALUABLE':
        return None
    return counts


def _incoming(window):
    total = Counter()
    for (_, target), count in window.items():
        total[target] += count
    return total


def marginal_votes(windows, observed=None):
    """Count incoming endpoint changes without using caller-target pairs.

    The score is abs(after - before) / sqrt(after + before).
    A verified zero window can show disappearance. An unverified empty
    window provides no evidence. This control uses one added channel.
    """
    counts = _observed_windows(windows, observed)
    if counts is None:
        return {}
    before, after = map(_incoming, counts)
    return {target: abs(after[target] - before[target]) /
                    math.sqrt(after[target] + before[target])
            for target in sorted(before.keys() | after.keys())
            if before[target] != after[target]}


def normalized_marginal_votes(windows, observed=None):
    """Compare each target's share of all edges, without caller identities.

    Each vote is half the absolute change in that target's share.
    A zero total has no defined share and provides no normalized evidence.
    """
    counts = _observed_windows(windows, observed)
    if counts is None:
        return {}
    before, after = map(_incoming, counts)
    left, right = sum(before.values()), sum(after.values())
    if not left or not right:
        return {}
    values = {target: abs(Fraction(after[target], right) -
                          Fraction(before[target], left)) / 2
              for target in sorted(before.keys() | after.keys())}
    return {target: float(value) for target, value in values.items() if value}


def normalized_edge_votes(windows, observed=None):
    """Compare target shares within each caller, then sum by target.

    This is a fixed hypothesis, not a fitted model. The score is invariant
    when all counts for a caller in either window get a positive multiplier.
    It gives every supported caller equal weight. Small samples can be noisy.

    A caller needs positive counts in both windows. A zero denominator has
    no conditional probability. This score cannot detect disappearance of a
    caller's sole edge when that caller has no edges in the other window.
    Exact fractions keep equal votes tied before the final float conversion.
    """
    counts = _observed_windows(windows, observed)
    if counts is None:
        return {}
    by_caller = []
    for window in counts:
        groups = defaultdict(Counter)
        for (caller, target), count in window.items():
            groups[caller][target] += count
        by_caller.append(groups)
    values = defaultdict(Fraction)
    for caller in sorted(by_caller[0].keys() & by_caller[1].keys()):
        before, after = by_caller[0][caller], by_caller[1][caller]
        left, right = sum(before.values()), sum(after.values())
        for target in sorted(before.keys() | after.keys()):
            values[target] += abs(Fraction(after[target], right) -
                                  Fraction(before[target], left)) / 2
    return {target: float(values[target]) for target in sorted(values) if values[target]}


def target_mapping(names, seed):
    """Return a fixed bijection over the complete, label-free service set."""
    names = sorted(set(names))
    if not all(isinstance(name, str) and name for name in names):
        raise ValueError('Service names must be nonempty strings.')
    shuffled = names.copy()
    random.Random('rpc-target-identity-v1:' + str(seed)).shuffle(shuffled)
    return dict(zip(names, shuffled))


def relabel_votes(votes, names, seed):
    """Use one target mapping for every case and both observation windows."""
    mapping = target_mapping(names, seed)
    if not set(votes) <= mapping.keys():
        raise ValueError('The fixed service set does not include every vote target.')
    return {mapping[target]: votes[target] for target in sorted(votes)}


def relabel_edges(windows, names, seed):
    """Relabel targets in both windows with the same bijection.

    This preserves edge weights, caller degrees, and the degree multiset
    across target identities. A fixed point is allowed in a random mapping.
    """
    mapping = target_mapping(names, seed)
    counts = _windows(windows)
    if any(name not in mapping for window in counts for edge in window for name in edge):
        raise ValueError('The fixed service set does not include every edge endpoint.')
    return [Counter({(caller, mapping[target]): count
                     for (caller, target), count in window.items()}) for window in counts]
