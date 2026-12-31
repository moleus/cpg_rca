"""Rebuild pre-issue production edges. No test outcomes or patch paths as inputs."""
import hashlib
import io
import json
import re
import subprocess
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ARCHIVE = Path('input/RCA-Cassandra-Calcite-chronology.zip')
PIN = '98f50fae2f0a9352d154a6a9380d744309a456a5c6e24e6d2f46dfbce843315f'
PARSERS = {'javafacts': '56be8e1102f44e0c906b2308f8dea7e746f7fd49db0046416f1ab03d7704bc93',
           'snapshot': '502948dbafc32a5cd06bbfaa992b569d8c64cd4cfc419778e6baca725934228c'}
WORK = Path('work')
LEX = ('text', 'summary', 'exc', 'log', 'frames', 'test')
TEXT_KEYS = ['f_lines', 'f_calls', 'f_throw_msg', 'f_class_said', 't_class_said',
             'f_name_said', 't_name_said', 'f_file_stack', 'f_file_log',
             'f_class_stack', 'f_class_log']
for channel in LEX:
    TEXT_KEYS.extend(('t_' if channel in LEX[:2] else 'f_') + field + '_' + channel
                     for field in ('bm', 'bmname', 'bmfile'))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def git(*args):
    return subprocess.check_output(['git', '-C', 'input/calcite.git', *args])


def features(z, key):
    # NPZ opens members lazily. Explicit allowlist, including the numeric matrix
    # whose *unselected* graph columns never enter the ranking calculation.
    with np.load(io.BytesIO(z.read('rawdata/' + key + '.npz')), allow_pickle=False) as a:
        cols = a['names'].tolist()
        xs = a['X'][:, [cols.index(f) for f in TEXT_KEYS]]
        return a['ids'], a['pool'], dict(zip(TEXT_KEYS, xs.T))


def project_rows(z):
    keep = ('key', 'snapshot', 'observed', 'created', 'available', 'snap_author', 'snap_commit')
    for line in z.read('test.jsonl').splitlines():
        r = json.loads(line)
        if r.get('group') == 'test':
            yield {k: r[k] for k in keep}


def rebuild():
    assert __debug__ and sha(ARCHIVE) == PIN
    for name, digest in PARSERS.items():
        assert sha(Path('engine', name + '.py')) == digest
    sys.path.insert(0, str(Path('engine').resolve()))
    import javafacts as j
    import snapshot as snap
    sys.setrecursionlimit(20000)
    WORK.mkdir(exist_ok=True)
    records, cache = [], {}
    with zipfile.ZipFile(ARCHIVE) as z, subprocess.Popen(
            ['git', '-C', 'input/calcite.git', 'cat-file', '--batch'],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE) as blobs:
        for i, r in enumerate(project_rows(z)):
            key, rev = r['key'], r['snapshot']
            assert re.fullmatch('CALCITE-[0-9]+', key) and re.fullmatch('[a-f0-9]{40}', rev)
            times = list(map(int, git('show', '-s', '--format=%at %ct', rev).split()))
            assert times == [r['snap_author'], r['snap_commit']]
            assert max(times) < r['created'] <= r['available']
            year = datetime.fromtimestamp(r['created'], timezone.utc).year
            assert 2018 <= year < 2024
            files = []
            for raw in git('ls-tree', '-r', rev).decode('utf8', 'replace').splitlines():
                meta, path = raw.split('\t', 1)
                if meta.startswith('100') and snap.production(path):
                    files.append((path, meta.split()[2]))
            active = {h for p, h in files}
            cache = {h: v for h, v in cache.items() if h in active}
            for h in sorted(active - cache.keys()):
                blobs.stdin.write((h + '\n').encode())
                blobs.stdin.flush()
                oid, kind, size = blobs.stdout.readline().split()
                assert oid.decode() == h and kind == b'blob'
                data = blobs.stdout.read(int(size))
                assert blobs.stdout.read(1) == b'\n'
                cache[h] = j.parse(data)
            g = snap.Snapshot([(p, cache[h]) for p, h in files])
            g.build()
            ids, pool, fields = features(z, key)
            assert np.all(np.diff(ids) > 0) and np.all((ids >= 0) & (ids < g.n))
            assert np.all(pool & 7) and not set(ids).intersection(r['observed'])
            for idx, mid in enumerate(ids):
                m = g.m(mid)
                assert fields['f_lines'][idx] == m[j.M_END] - m[j.M_START] + 1, (i, idx)
                assert fields['f_calls'][idx] == len(m[j.M_CALLS]), (i, idx)
            obs = np.array([a for a in r['observed'] if 0 <= a < g.n], dtype=np.int32)
            edges = np.stack([g.src, g.dst], axis=1).astype(np.int32)
            dest = WORK / f'case{i:02}.npz'
            np.savez_compressed(dest, n=g.n, edges=edges, obs=obs, ids=ids, pool=pool, **fields)
            records.append(dict(key=key, snapshot=rev, created=r['created'], year=year,
                                available=r['available'], methods=g.n, edges=len(edges),
                                observed=len(obs), dropped_test=len(r['observed'])-len(obs),
                                candidates=len(ids), file=dest.name, sha256=sha(dest)))
            print(i, year, rev[:9], g.n, len(edges), len(obs), len(ids), flush=True)
        blobs.stdin.close()
        assert blobs.wait() == 0
    assert len(records) == len({r['snapshot'] for r in records}) == 31
    assert sorted(records, key=lambda x: x['created']) == records
    (WORK / 'cohort.json').write_text(json.dumps(records, indent=2) + '\n')


if __name__ == '__main__':
    rebuild()
