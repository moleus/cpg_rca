"""Diagnostic only. Run the pinned calls() with a local input adapter."""
import contextlib
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
from own import build


def replay(folder, expected):
    folder = folder.resolve()
    sys.path.insert(0, str(folder / 'a420a29/research/flow/joern'))
    import compare
    import bench

    controls = Path(__file__).resolve().parent / 'control'
    fixtures = folder / 'input/research/flow/javac/defects'

    def opened(store, case):
        root = controls if case in ('plain', 'with_abstract') else fixtures
        snap, graph, names = build(root / case)
        ids = {key: i for i, key in enumerate(names)}
        # No method filtering. Fail on any unmatched expected endpoint.
        pairs = sorted((ids[u], ids[v]) for ((program, u), (_, v)) in expected if program == case)
        return SimpleNamespace(snap=snap, graph=graph, label=names.__getitem__,
                               built=0., ran=set(ids.values()), real=pairs, tests=set(), homes=set())

    out = {}
    original = bench.Store, bench.opened, bench.through_test
    try:
        # Supply in-memory examples in place of Defects4J packages.
        bench.Store = lambda *args: SimpleNamespace(fresh=lambda: None)
        bench.opened = opened
        for mode in ('conditional', 'unfiltered'):
            if mode == 'unfiltered':
                bench.through_test = lambda *args: False
            with tempfile.TemporaryDirectory(dir=folder) as td, contextlib.chdir(td):
                with open('comparison.log', 'w') as log, contextlib.redirect_stdout(log):
                    compare.calls(str(folder / 'edges.tsv'), [])
                rows = json.loads(Path('calls.json').read_text())
            sections = {name: dict(expected=0, own_hits=0, joern_hits=0) for name in
                        ('plain', 'with_abstract', 'mre')}
            for case, row, _ in rows:
                section = sections[case if case in ('plain', 'with_abstract') else 'mre']
                for kind in ('written in the caller', 'made by a library or the language'):
                    section['expected'] += row.get(kind, 0)
                    section['own_hits'] += row.get(str((kind, 'this graph')), 0)
                    section['joern_hits'] += row.get(str((kind, 'joern')), 0)
            out[mode] = sections
    finally:
        bench.Store, bench.opened, bench.through_test = original
    return out
