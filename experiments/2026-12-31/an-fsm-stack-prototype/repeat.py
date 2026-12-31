"""Cross-check two disposable replay trees, allowing different DOT edge order."""
import json
from pathlib import Path
import sys
from language import compare_toys, controls, fingerprint, read, sha
from reproduce import files, SERVICES, TREES


def check(first, second):
    results = {}
    for service in SERVICES:
        assert read(first / (service + '.input')) == read(second / (service + '.input'))
        for tree in TREES:
            name = tree + '.' + service + '.roots'
            assert read(first / name) == read(second / name)
        if service != 'toys':
            assert controls(first, service) == controls(second, service)
    for name in ['an.aj', 'up.aj', 'base.aj']:
        assert read(first / name) == read(second / name)
    a, b = compare_toys(first), compare_toys(second)
    assert a == b
    results['java_digest'] = fingerprint(a)
    results['dot_ordered_sha256'] = [sha((d / 'services/toys/export.dot').read_bytes()) for d in (first, second)]
    for variant in ['base', 'up', 'an8', 'acan8']:
        pairs = [files(d / 'built' / variant, '*.fsm.json') for d in (first, second)]
        x, y = pairs
        assert x.keys() == y.keys()
        if variant.endswith('8'):
            assert x == y
        results[variant] = dict(count=len(x), digests=list(map(fingerprint, pairs)),
                                different_bytes=sorted(key for key in x if x[key] != y[key]))
    return results


if __name__ == '__main__':
    print(json.dumps(check(*map(Path, sys.argv[1:])), indent=2, sort_keys=True))
