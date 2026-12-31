"""Evaluation-only transport. Requires an intact blind prediction seal."""
from collections import Counter
import re
from urllib.parse import urlsplit
from common import OUT, P, Exclude, canonical, date, get, keyhash, read, save, search, sha, start


def predictions(row):
    pred = read(P / (row['id'] + '.prediction.json'))
    assert sha(canonical(pred)) == row['prediction']
    return pred


def ledger():
    start()
    rows = read(P / 'blind.json')
    seal = read(OUT / 'seal.json')
    assert sha(canonical(rows)) == seal['ledger_sha256']
    for f, h in seal['inputs'].items():
        assert sha(open(f, 'rb').read()) == h
    return rows


def fetch():
    rows = [r for r in ledger() if r['status'] == 'ranked']
    for r in rows:
        predictions(r)
    by_id = {keyhash(k)[:16]: v for k, v in read(P / 'attachments.json').items()}
    stats = Counter()
    for i in range(0, len(rows), 30):
        group = rows[i:i + 30]
        pending = [r for r in group if not (P / (r['id'] + '.audit.json')).exists()]
        if not pending:
            continue
        keys = [by_id[r['id']]['key'] for r in pending]
        try:
            page = search('key in (' + ','.join(keys) + ')', 'fixVersions,resolutiondate')
            fixes = {issue['key']: issue['fields'] for issue in page['issues']}
        except Exclude as e:
            fixes = {}
            failure = str(e)
        else:
            failure = 'missing_version_response'
        def get_case(r):
            a = by_id[r['id']]
            assert a['opened'] == r['opened'] and a['project'] == r['project']
            assert date(a['opened']) < date(a['attached']) <= date(a['resolved'])
            info = dict(attached=a['attached'], resolved=a['resolved'])
            f = fixes.get(a['key'])
            if f and f['resolutiondate'] == a['resolved']:
                info['versions'] = [v['name'] for v in f['fixVersions']
                                    if re.fullmatch(r'\d+(?:\.\d+)+', v['name'])]
            else:
                info['version_error'] = 'updated_date' if f else failure
            try:
                url = a['url']
                if not re.fullmatch(r'/jira/secure/attachment/\d+/[^/{}\[\]]+', urlsplit(url).path):
                    raise Exclude('unsupported_url')
                raw, _ = get(url, 500000)
                if len(raw) != a['size']:
                    raise Exclude('attachment_size_changed')
                if b'\x00' in raw:
                    raise Exclude('binary')
                (P / (r['id'] + '.diff')).write_bytes(raw)
                info.update(status='read', sha256=sha(raw))
            except Exclude as e:
                info.update(status=str(e))
            save(P / (r['id'] + '.audit.json'), info)
            return info['status']

        # One dispatch every 350 ms, no more than three transfers in flight.
        import time
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=3) as pool:
            jobs = []
            for r in pending:
                if len(jobs) >= 3:
                    stats[jobs.pop(0).result()] += 1
                jobs.append(pool.submit(get_case, r))
                time.sleep(.35)
            for job in jobs:
                stats[job.result()] += 1
        print(i, stats, flush=True)


if __name__ == '__main__':
    fetch()
