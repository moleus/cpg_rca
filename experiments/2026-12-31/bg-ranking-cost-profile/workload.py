"""One fixed Java snapshot and a deterministic INFO/DEBUG workload. No historical inputs."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import pickle
import random
import subprocess
import sys
import time
import zipfile

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

import features
import javafacts
import observe
from snapshot import Snapshot, production
import train

SEED = 20261231
N = 16
FIT = 64
VARIANTS = ('flat', 'full')
CLOCK = time.perf_counter_ns


def check(ok, what):
    if not ok:
        raise ValueError(what)


def digest(*items):
    """Distinguish shape, dtype, ordered bytes and field names, including signed zeros."""
    h = hashlib.sha256()
    for x in items:
        if isinstance(x, np.ndarray):
            meta = (x.dtype.str, x.shape)
            data = np.ascontiguousarray(x).tobytes()
        else:
            meta = 'json'
            data = json.dumps(x, sort_keys=True, default=int).encode()
        h.update(json.dumps((meta, len(data))).encode())
        h.update(data)
    return h.hexdigest()


def rss():
    mem = {}
    for line in Path('/proc/self/status').read_text().splitlines():
        if line.startswith(('VmHWM:', 'VmRSS:')):
            mem[line.split(':')[0]] = int(line.split()[1])
    return mem['VmRSS'], mem['VmHWM']


def build(jar):
    baseline, _ = rss()
    t = CLOCK()
    with zipfile.ZipFile(jar) as z:
        paths = sorted(p for p in z.namelist() if production(p))
        data = [z.read(p) for p in paths]
        shas = [hashlib.sha256(d).hexdigest() for d in data]
        blobs = dict(zip(shas, data))
    a = CLOCK()
    files = [(p, javafacts.parse(b)) for p, b in zip(paths, data)]
    b = CLOCK()
    s = Snapshot(files)
    s.build()
    end = CLOCK()
    _, peak = rss()
    stats = dict(read_ns=a-t, parse_ns=b-a, graph_ns=end-b, total_ns=end-t,
                 baseline_kib=baseline, peak_kib=peak)
    manifest = dict(files=len(paths), types=len(s.types), methods=s.n, calls=len(s.src),
                    reads=len(s.reads), writes=len(s.writes),
                    graph=digest(paths, shas, s.m_type, s.m_file, s.m_local,
                                 s.src, s.dst, s.w, s.reads, s.writes))
    return (s, shas, blobs), stats, manifest


def queries(graph):
    """Only site coordinates come from the snapshot. All messages are ours."""
    s = graph[0]
    sites = sorted({(s.path(i).rsplit('/', 1)[-1][:-5], line, level.upper())
                    for i in range(s.n) for level, parts, line, _ in s.m(i)[javafacts.M_LOGS]
                    if level in ('info', 'debug') and features.literals(parts)})
    rng = random.Random(SEED)
    rng.shuffle(sites)
    topics = ['response buffer ready', 'session cache updated', 'request header parsed',
              'server connector started', 'handler context ready', 'stream content delivered',
              'resource lookup completed', 'channel output flushed', 'session cookie recorded',
              'request path mapped', 'context listener registered', 'response data written']
    rng.shuffle(topics)
    out = []
    for i in range(N + FIT):
        if i % 2:
            cls, line, level = 'SampleReporter', 1, 'INFO'
        else:
            cls, line, level = sites[i // 2]
        msg = topics[(i // 2) % len(topics)]
        out.append(f'12:30:{i % 60:02d} {level} sample.{cls}:{line} - {msg} batch {i}')
    return out


class NoHistory:
    def __call__(self, path):
        return (0, 0, 0, 0, 0)

    def together(self, paths):
        return {}


class SharedCase(features.Case):
    """Reuse only query-independent attributes within one immutable snapshot."""
    def index_text(self):
        if not self.shared.text:
            super().index_text()
            self.shared.text = self.docs, self.lens, self.rows, self.df
        self.docs, self.lens, self.rows, self.df = self.shared.text

    def matrices(self):
        if not self.shared.csr:
            super().matrices()
            self.shared.csr = self.down, self.up, self.both, self.data
        self.down, self.up, self.both, self.data = self.shared.csr


class Session:
    def __init__(self, graph, shared):
        self.graph = graph
        self.files = features.FileCache()
        self.shared = shared
        self.csr = self.text = None
        self.trees, self.calls = {}, {}

    def extract(self, query):
        s, shas, blobs = self.graph
        cls = SharedCase if self.shared else features.Case
        case = cls(s, shas, self.files, observe.parse(query), '', blobs.__getitem__)
        if self.shared:
            case.shared = self
            case.trees, case.calls_memo = self.trees, self.calls
        return features.compute(case, NoHistory(), lambda *args: {})


def select(result):
    names, values, bits, _, observed = result
    use = (bits & 3) > 0
    use[list(observed)] = False
    rows = np.flatnonzero(use).astype(np.int32)
    return {'method': rows} | {c: values[c][rows].astype(np.float32, copy=False) for c in names}


def signature(result):
    names, values, bits, info, observed = result
    return digest(names, bits, info, sorted(observed), *(values[n] for n in names))


def fixture(root, graph, lines):
    """Generate private, short-lived inputs for unmodified train.py."""
    rng = np.random.default_rng(SEED)
    refs, held, counts, masks = [], [], [], Counter()
    s = graph[0]
    for group, indices in [('fit', range(N, len(lines))), ('check', range(N))]:
        dest = root / f'features-{group}-0-0.parquet'
        labels = []
        writer = None
        for i in indices:
            res = Session(graph, False).extract(lines[i])
            names, values, bits, info, observed = res
            c = select(res)
            check(info['logs'] == 1 and not info['frames'] and bool(info['emitters']) == (i % 2 == 0),
                  f'log fixture {i}: {info}')
            check(len(c['method']) >= 4, ('short pool', i))
            rows = np.flatnonzero(bits)
            ids = rng.choice(c['method'], 3, replace=False)
            key = f'q{i:03d}'
            labels.append(json.dumps(dict(project=group, key=key,
                               truth=[dict(method=int(m), observed=False) for m in ids])))
            meta = dict(case=[key] * len(rows), method=rows.astype(np.int32),
                        file=np.asarray(s.m_file, np.int32)[rows], pool=bits[rows].astype(np.int8),
                        observed=np.isin(rows, list(observed)))
            tab = pa.table(meta | {k: values[k][rows].astype(np.float32) for k in names})
            if writer is None:
                writer = pq.ParquetWriter(dest, tab.schema)
            writer.write_table(tab)
            if group == 'check':
                refs.append(signature(res))
                held.append(c)
                counts.append(len(c['method']))
                masks.update(map(int, bits[c['method']]))
        writer.close()
        (root / f'labels-{group}-0-0.jsonl').write_text('\n'.join(labels) + '\n')
    return refs, held, counts, dict(masks)


def load_models(root, v):
    return [train.lgb.Booster(model_file=str(root / f'model-check-{v}-{i}.txt'))
            for i in range(train.SEEDS)]


def score(cols, names, models):
    x = [train.design(c, names, None, 0) for c in cols]
    matrix = x[0] if len(x) == 1 else np.concatenate(x)
    scores = sum(m.predict(matrix) for m in models)
    pieces = np.split(scores, np.cumsum([len(a) for a in x])[:-1])
    return [(c['method'], a, c['method'][np.argsort(-a)]) for c, a in zip(cols, pieces)]


def oracle(root, graph):
    lines = queries(graph)
    refs, held, counts, masks = fixture(root, graph, lines)
    # A synthetic dev project is sufficient for the original CLI.
    (root / 'projects.json').write_text(json.dumps({'dev': ['fit']}))
    subprocess.run([sys.executable, '-B', str(root / 'train.py'), '--data', str(root),
                    '--test', 'check', '--variants', *VARIANTS, '--out', str(root),
                    '--beyond', '--pool', '3', '--threads', '1', '--save-scores',
                    '--save-top', str(graph[0].n)], check=True)
    truth = train.labels(root, {'check'})
    loaded = list(train.load(root, {'check'}, truth, beyond=True))
    check(len(loaded) == N, 'CLI fixture count')
    scores = pq.read_table(root / 'scores-check.parquet')
    tops = {(t['case'], t['variant']): t['top'] for t in
            map(json.loads, (root / 'top-check.jsonl').read_text().splitlines())}
    result = dict(queries=digest(lines), features=digest(refs), pool=digest(*(c['method'] for c in held)),
                  mask_histogram=masks, by_emitter={k: dict(n=len(x), rows=sum(x), lo=min(x), hi=max(x))
                    for k, x in [('yes', counts[::2]), ('no', counts[1::2])]}, models={})
    expected = {}
    for v in VARIANTS:
        names, shuffle = train.columns(v, list(held[0]))
        check(not shuffle, 'unexpected permutation')
        models = load_models(root, v)
        expected[v] = []
        matrices = []
        start = 0
        for i, (_, key, c, _) in enumerate(loaded):
            x = train.design(c, names, None, 10**6+i)
            matrices.append(digest(x))
            check(digest(x) == digest(train.design(held[i], names, None, 0)), 'input design')
            ids, raw, order = score([c], names, models)[0]
            block = scores.slice(start, len(ids))
            start += len(ids)
            check(digest(ids) == digest(block['method'].to_numpy()) == digest(held[i]['method']), 'pool')
            check(digest((raw / len(models)).astype(np.float32)) == digest(block[v].to_numpy()), 'scores')
            check(order.tolist() == tops[key, v], 'order')
            expected[v].append(digest(ids, raw, order))
        check(start == len(scores), 'extra rows')
        result['models'][v] = dict(columns=len(names), width=x.shape[1], design=digest(matrices),
                            outputs=digest(expected[v]), trees=[m.num_trees() for m in models],
                            splits=[int(m.feature_importance().sum()) for m in models],
                            files=[hashlib.sha256((root / f'model-check-{v}-{i}.txt').read_bytes()).hexdigest()
                                   for i in range(len(models))])
    # Independent uncached oracle above. Reverse traversal exposes order-dependent state.
    for shared in (False, True):
        session = Session(graph, shared)
        for i in [*range(N), *reversed(range(N))]:
            check(signature(session.extract(lines[i])) == refs[i], 'all features, masks, info, observed')
    (root / 'query.json').write_text(json.dumps([lines[:N], expected]))
    with (root / 'held.p').open('wb') as h:
        pickle.dump(held, h, protocol=5)
    (root / 'oracle.json').write_text(json.dumps(result, indent=2))
    print('Exact parity. Held-out pool sizes:', counts, flush=True)
