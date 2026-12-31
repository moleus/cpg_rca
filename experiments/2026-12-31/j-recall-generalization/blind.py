"""Generate predictions and a content-only seal before reading evaluation inputs."""
import io
import resource
import statistics
import time
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from zipfile import ZipFile

from common import P, OUT, Exclude, LOCKS, canonical, date, keyhash, prior, read, save, sha, source, start


def as_project(jar):
    """Supply the release source tree layout expected by B without changing B."""
    out = io.BytesIO()
    with ZipFile(jar) as src, ZipFile(out, 'w') as dst:
        for name in sorted(src.namelist()):
            if not name.endswith('.java'):
                continue
            assert not name.startswith('/') and '..' not in name.split('/')
            dst.writestr('release/src/main/java/' + name, src.read(name))
    out.seek(0)
    return out


def predict_group(work):
    # Deeply nested Java expressions can exceed Python’s default on real releases.
    import sys
    sys.setrecursionlimit(30000)
    from retrieval import ARMS, BUDGET, corpus, rank
    (coord, version), rows = work
    jar, metadata = source(coord, version)
    ms, info = corpus(as_project(jar))
    universe = [m.identity() for m in ms]
    digest = sha(canonical(universe))
    save(P / (digest + '.universe.json'), universe)
    timing = defaultdict(list)
    for r in rows:
        query = r.pop('query')
        r.update(info, source=metadata, universe=digest)
        if len(ms) < BUDGET:
            r['status'] = 'too_few_methods'
            continue
        result = rank(ms, query)
        for arm, value in result.pop('ms').items():
            timing[arm].append(value)
        assert set(result['order']) == set(ARMS)
        for order in result['order'].values():
            assert len(order) == len(set(order)) == BUDGET
            assert min(order) >= 0 and max(order) < len(ms)
        r.update(status='ranked', prediction=sha(canonical(result)))
        save(P / (r['id'] + '.prediction.json'), result)
    return rows, timing, resource.getrusage(resource.RUSAGE_SELF).ru_maxrss


def inputs():
    selected = read(P / 'selected.json')
    for i in range(0, len(selected), 25):
        cases = read(P / f'opening-{i}.json')
        for r in selected[i:i + 25]:
            key = r.pop('key')
            r.update(id=keyhash(key)[:16], **cases[key])
            if r['status'] == 'ready':
                r['query_sha'] = sha(r['query'].encode())
                try:
                    listed, coord, version = prior(r['project'], date(r['opened']))
                    r.update(coord=coord, version=version, listed=listed.isoformat())
                except Exclude as e:
                    r['status'] = str(e)
            yield r


def run():
    start()
    before = time.monotonic()
    groups, rows = defaultdict(list), []
    for r in inputs():
        if r['status'] != 'ready':
            r.pop('query', None)
            rows.append(r)
        else:
            groups[(r['coord'], r['version'])].append(r)
    print(len(groups), 'release groups', len(rows), 'excluded', flush=True)
    jobs = []
    measurements = defaultdict(list)
    peaks = []
    with ProcessPoolExecutor(max_workers=4) as pool:
        for (c, v), batch in sorted(groups.items(), key=lambda p: -len(p[1])):
            try:
                path, meta = source(c, v)
                ok = []
                for r in batch:
                    if date(meta['published']) >= date(r['opened']):
                        r.update(status='source_not_prior')
                        r.pop('query')
                        rows.append(r)
                    else:
                        ok.append(r)
                if ok:
                    jobs.append(pool.submit(predict_group, ((c, v), ok)))
            except Exclude as e:
                for r in batch:
                    r['status'] = str(e)
                    r.pop('query')
                    rows.append(r)
            if (len(jobs) % 10 == 0):
                print(len(jobs), 'ready sources', sum(j.done() for j in jobs), 'done', flush=True)
        for job in jobs:
            batch, times, peak = job.result()
            rows.extend(batch)
            peaks.append(peak)
            for k, values in times.items():
                measurements[k].extend(values)
    rows.sort(key=lambda r: r['id'])
    assert len(set(r['id'] for r in rows)) == len(rows) == len(read(P / 'selected.json'))
    assert all('query' not in r and 'key' not in r for r in rows)
    save(P / 'blind.json', rows)
    seal = dict(ledger_sha256=sha(canonical(rows)), pinned=LOCKS,
                status=dict(Counter(r['status'] for r in rows)),
                inputs={f: sha(open(f, 'rb').read()) for f in ('blind.py', 'sample.py', 'common.py')},
                selected_sha256=sha(canonical([r['id'] for r in rows])))
    save(OUT / 'seal.json', seal)
    print(seal['status'], seal['ledger_sha256'])
    save(OUT / 'cost.json', dict(
        seconds=round(time.monotonic() - before, 2), max_single_worker_rss_kib=max(peaks, default=0),
        median_ms={k: round(statistics.median(v), 3) for k, v in measurements.items()},
        p95_ms={k: round(sorted(v)[int(.95 * (len(v)-1))], 3) for k, v in measurements.items()}))


if __name__ == '__main__':
    run()
