"""Generate outcomes-blind ranks. No label-reading functions in this module."""
import json
from pathlib import Path
import numpy as np
from scipy.stats import rankdata
from prepare import LEX, WORK, sha
from graph import N_DRAWS, draw, subseed

SEEDS = (41, 73, 137)
SCENARIOS = ('planted', 'popularity', 'disconnected')
BONUS = np.array([0., .6, .3])


def lexical(f):
    total = np.zeros(len(f['f_calls']))
    weights = 0
    for channel in LEX:
        pref = 't_' if channel in LEX[:2] else 'f_'
        body, name, file = [f[pref+x+'_'+channel].astype(float) for x in ('bm','bmname','bmfile')]
        signal = body + name + .25*file
        pos = signal > 0
        if pos.any():
            weight = 2 if channel == 'text' else 1
            total[pos] += weight*20/(19+rankdata(-signal[pos], method='average'))
            weights += weight
    context = [(np.maximum(f['f_class_said'], f['t_class_said']) > 0),
               (np.maximum(f['f_name_said'], f['t_name_said']) > 0),
               (np.minimum(f['f_file_stack'], f['f_file_log']) < 99),
               (np.minimum(f['f_class_stack'], f['f_class_log']) < 99),
               (f['f_throw_msg'] > 0)]
    return total/max(1, weights) + .2*np.sum(context, axis=0)


def scores_to_ranks(text, degree, distances):
    """Rows are T, D, G, then the 399 rewired graphs."""
    assert distances.shape == (N_DRAWS+1, len(text))
    assert np.isfinite(text).all()
    degree_score = text + .10*np.log1p(degree.astype(float))
    ranks = rankdata(-np.vstack((text, degree_score, degree_score + BONUS[distances])),
                     method='max', axis=1)
    assert len(text)<65536
    return ranks.astype(np.uint16)


def real(i, row):
    path = WORK / row['file']
    assert row['sha256'] == sha(path)
    with np.load(path, allow_pickle=False) as a, np.load(WORK/f'dist{i:02}.npz') as b:
        assert str(b['input_hash']) == row['sha256']
        deg = np.bincount(a['edges'].ravel(), minlength=int(a['n']))
        assert int(b['seed']) == subseed(1, i)
        base = {k:a[k] for k in a.files if k.startswith(('f_', 't_'))}
        for mask in (5, 7):
            use = (a['pool'] & mask) > 0
            ids = a['ids'][use]
            text = lexical({k:v[use] for k,v in base.items()})
            dist = b['dist'][:,use]
            ranks = scores_to_ranks(text, deg[ids], dist)
            dest = WORK/f'real{i:02}_{mask}.npz'
            np.savez(dest, ids=ids, ranks=ranks, degree=deg[ids], distance=dist[0])
            yield dict(file=dest.name, sha256=sha(dest), i=i, pool=mask, year=row['year'],
                       project='calcite', anchors=row['observed'])


def toy(seed, project, year):
    rng = np.random.default_rng(subseed(2, seed, project, year))
    nodes = np.arange(120)
    active = nodes[:108]
    weights = np.where(active < 8, 12., 1.)
    edges = []
    for src in active:
        prob = weights*(active != src)
        edges.extend((src, dst) for dst in rng.choice(active, 4, replace=False, p=prob/prob.sum()))
    edges = np.array(edges, np.int32)
    degree = np.bincount(edges.ravel(), minlength=120)
    anchor = rng.choice(active, 12)
    queries = [[a] for a in anchor]
    text = np.clip(rng.uniform(0, 1, (12, 120)) + rng.normal(0, .1, (12,120)), 0, 1)
    dist, audit, _ = draw(120, edges, queries, subseed(3, seed, project, year))
    ids = np.stack([nodes[nodes != a] for a in anchor])
    ranks = np.stack([scores_to_ranks(text[q, idx], degree[idx], dist[:, q][:,idx])
                      for q,idx in enumerate(ids)])
    dest=WORK/f'toy{seed}_{project}_{year}.npz'
    np.savez(dest, edges=edges, degree=degree, anchor=anchor, text=text,
             ids=ids, ranks=ranks, dist=dist[0], audit=audit)
    return dict(file=dest.name, sha256=sha(dest), seed=seed, project=project, year=year)


def lock(rows, name):
    out = WORK/(name+'.json')
    out.write_text(json.dumps(rows, sort_keys=True, indent=2)+'\n')
    print(name, len(rows), 'locks', sha(out), flush=True)


if __name__ == '__main__':
    WORK.mkdir(exist_ok=True)
    import sys
    assert __debug__ and sys.argv[1:] in (['toy'], ['real'])
    if sys.argv[1] == 'toy':
        lock([toy(s,p,y) for s in SEEDS for p in range(8) for y in range(3)], 'toy_pred')
    else:
        cases = json.loads((WORK/'cohort.json').read_text())
        lock([entry for i,r in enumerate(cases) for entry in real(i,r)], 'real_pred')
