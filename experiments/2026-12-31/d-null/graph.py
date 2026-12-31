"""Checked NumPy interface. Row zero is always the observed graph."""
import ctypes as ct
from pathlib import Path
import numpy as np

N_DRAWS = 399
MASTER = 20261231
LIB = ct.CDLL(str(Path(__file__).with_name('switch.so').resolve()))
LIB.run.argtypes = [ct.c_int]*4 + [ct.c_uint64] + [ct.c_void_p]*5
LIB.run.restype = ct.c_int


def subseed(*parts):
    return int(np.random.SeedSequence([MASTER, *parts]).generate_state(1, dtype=np.uint64)[0])


def draw(n, edges, queries, seed, draws=N_DRAWS, debug=False):
    edges = np.ascontiguousarray(edges, dtype=np.int32)
    assert edges.ndim == 2 and edges.shape[1] == 2 and n > 0
    anchors = np.zeros((len(queries), n), np.uint8)
    for i, ids in enumerate(queries):
        anchors[i, list(ids)] = 1
    dist = np.zeros((draws+1, len(queries), n), np.uint8)
    audit = np.zeros((draws+1, 2), np.float64)
    dump = np.zeros((draws, len(edges)), np.int32) if debug else None
    status = LIB.run(n, len(edges), len(queries), draws, seed,
                     edges.ctypes.data, anchors.ctypes.data, dist.ctypes.data,
                     audit.ctypes.data, dump.ctypes.data if debug else None)
    if status:
        raise ValueError(f'graph invariant failed, code {status}')
    return dist, audit, dump


def graph_case(i):
    from prepare import WORK, sha
    import json
    r = json.loads((WORK/'cohort.json').read_text())[i]
    p = WORK/r['file']
    assert sha(p) == r['sha256']
    with np.load(p, allow_pickle=False) as a:
        dist, audit, _ = draw(int(a['n']), a['edges'], [a['obs']], subseed(1, i))
        out = dist[:, 0, a['ids']]
        np.savez_compressed(WORK/f'dist{i:02}.npz', dist=out, audit=audit,
                            input_hash=r['sha256'], seed=np.uint64(subseed(1, i)))
    print('done', i, 'mean acceptance, overlap', audit[1:].mean(0), flush=True)


if __name__ == '__main__':
    from concurrent.futures import ProcessPoolExecutor
    with ProcessPoolExecutor(3) as workers:
        list(workers.map(graph_case, range(31)))
