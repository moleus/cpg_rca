"""Directed method pair sets. Unknown pairs are out of scope for both tools."""
from itertools import product


def ratio(a, b):
    return round(a / b, 6) if b else None


def counts(truth, predicted):
    tp = len(truth & predicted)
    return dict(hits=tp, missing=len(truth - predicted), extra=len(predicted - truth),
                precision=ratio(tp, len(predicted)), recall=ratio(tp, len(truth)))


def audit(truth, own, upstream, flagged, unknown=frozenset()):
    """flagged is the output of through_test (or a stipulated test double)."""
    if truth & unknown or not flagged <= truth:
        raise ValueError("invalid scope")
    # Equivalent to keeping own.can_call(e) or not through_test(e).
    dropped = flagged - own
    kept = truth - dropped
    result = dict(expected=len(truth), conditional_expected=len(kept),
                  removed=len(dropped), masked_pairs=len(unknown))
    for name, edges in [('own', own), ('upstream', upstream)]:
        result[name] = dict(fixed=counts(truth, edges - unknown),
                            unscored_predictions=len(edges & unknown),
                            conditional_hits=len(kept & edges),
                            conditional_recall=ratio(len(kept & edges), len(kept)),
                            dropped_hits=len(dropped & edges))
    return result


def examples():
    # A and B have known direct calls. X is an independently known false edge.
    expected = {('A', 'f'), ('B', 'g')}
    a, b = {('A', 'f')}, {('B', 'g')}
    x = {('A', 'g')}
    return {k: audit(expected, a | x, u, f) for k, u, f in [
        ('tie_broken', b, b), ('joint_miss', a, b),
        ('no_flag', b, set()), ('both_flagged', b, expected)]}


def exhaustive(n=3):
    """Count all ordered triples of subsets. No data-generating probabilities."""
    keys = ('decrease', 'equal', 'increase', 'undefined')
    tally = {name: dict.fromkeys(keys, 0) for name in ('own', 'upstream')}
    truth = set(range(n))
    subsets = [{i for i in truth if bits >> i & 1} for bits in range(1 << n)]
    for own, other, flagged in product(subsets, repeat=3):
        kept = truth - (flagged - own)
        for k, p in [('own', own), ('upstream', other)]:
            delta = n * len(kept & p) - len(kept) * len(p)
            sign = keys[3 if not kept else 1 + (delta > 0) - (delta < 0)]
            tally[k][sign] += 1
    return tally


if __name__ == '__main__':
    import json
    print(json.dumps(dict(examples=examples(), exhaustive=exhaustive()), indent=2))
