"""Paired, in-process measurements on the same immutable MultiDiGraph."""
import gc
import json
from pathlib import Path
import platform
from statistics import median
import sys
from time import perf_counter_ns

import networkx as nx
import pydot


def snapshot(root):
    # Load the two exact snapshots separately. Classes retain their own module globals.
    for name in list(sys.modules):
        if name == 'builder' or name == 'src' or name.startswith('src.'):
            del sys.modules[name]
    sys.path.insert(0, str(root))
    try:
        import builder
        assert Path(builder.__file__).resolve().parent == root
        return builder
    finally:
        sys.path.pop(0)


def paired(functions, loops):
    samples = [[], []]
    result = [f() for f in functions]
    for i in range(11):
        for j in (i % 2, 1 - i % 2):
            f = functions[j]
            gc.collect()
            start = perf_counter_ns()
            for _ in range(loops):
                value = f()
            elapsed = perf_counter_ns() - start
            assert value == result[j]
            samples[j].append(round(elapsed / loops / 1e6, 6))
    return {name: dict(median_ms=median(times), samples_ms=times, count=n, loops=loops)
            for name, times, n in zip(('base', 'treatment'), samples, result)}


def enumeration(flow, call_ids):
    # Include AST-call attribute extraction and candidate filtering. Index already built.
    idx = flow._fn_index
    targets = getattr(flow, '_targets', None)

    def run():
        sites = flow._mc._collect_call_sites(call_ids)
        if targets is None:
            return sum(c.method_full_name in idx for c in sites)
        return sum(name in idx for c in sites for name in targets.for_site('', c))
    return run


def synthetic(n, degree):
    g = nx.MultiDiGraph()
    for i in range(degree):
        name = f'm{i:03}'
        g.add_node(name, label='"METHOD"', NAME=f'"{name}"', FULL_NAME=f'"{name}"',
                   IS_EXTERNAL='"false"')
    ids = {f'c{i}' for i in range(n)}
    for c in ids:
        g.add_node(c, label='"CALL"', METHOD_FULL_NAME='"m000"', NAME='"work"')
        for i in reversed(range(degree)):
            g.add_edge(c, f'm{i:03}', label='"CALL"')
    return g, ids


def main():
    before, after, dot, output = map(lambda x: Path(x).resolve(), sys.argv[1:])
    modules = [snapshot(before), snapshot(after)]
    g = modules[0].load_cpg(dot)
    roots = sorted(n for n, data in g.nodes(data=True)
                   if data.get('label') == '"METHOD"' and data.get('IS_EXTERNAL') == '"false"'
                   and data['FULL_NAME'].startswith('"parcel.Parcel.')
                   and not data['NAME'].startswith('"<'))
    assert len(roots) == 12
    flows = [m.EntrypointFlow(g, max_depth=5) for m in modules]
    assert not hasattr(flows[0], '_targets') and hasattr(flows[1], '_targets')
    data = dict(python=platform.python_version(), networkx=nx.__version__, pydot=pydot.__version__,
                machine=platform.machine(), roots=len(roots), repetitions=11)
    data['init'] = paired([lambda m=m: len(m.EntrypointFlow(g)._fn_index) for m in modules], 10)
    data['detector'] = paired([lambda m=m: len(m.EntrypointDetector(g).detect()) for m in modules], 10)
    data['fixed_roots'] = paired([lambda f=f: sum(f.build(n).total_invocations for n in roots)
                                  for f in flows], 1)
    for n, d in [(256, 1), (256, 4), (256, 32), (256, 256), (1024, 4)]:
        toy, ids = synthetic(n, d)
        key = f'collect_select_{n}x{d}'
        data[key] = paired([enumeration(m.EntrypointFlow(toy), ids) for m in modules], 3)
        assert data[key]['treatment']['count'] == n * min(d, 2)
    output.write_text(json.dumps(data, indent=2) + '\n')
    for key, v in data.items():
        if isinstance(v, dict):
            print(key, *(v[m]['median_ms'] for m in ('base', 'treatment')))


if __name__ == '__main__':
    main()
