"""Join sealed predictions to evaluation-only labels. Output contains measurements."""
import csv
from collections import Counter, defaultdict
from common import OUT, P, canonical, date, read, save, sha, urljar
from evidence import ledger, predictions
from summarize import ARMS, PRIMARY, report


def millis(left, right):
    return round((date(right) - date(left)).total_seconds() * 1000)


def pair(row, a):
    pred = predictions(row)
    truth = set(a['targets'])
    assert truth and min(truth) >= 0 and max(truth) < row['methods']
    before = row['source']['published']
    later = a.get('later', {}).get('published')
    r = dict(id=row['id'], project=row['project'], cohort=a['status'], reason=a.get('reason', ''),
             opened=date(row['opened']).year,
             pre_open_ms=millis(before, row['opened']),
             open_attach_ms=millis(row['opened'], a['attached']),
             attach_resolve_ms=millis(a['attached'], a['resolved']),
             resolve_post_ms=millis(a['resolved'], later) if later else '',
             methods=row['methods'], java_files=row['java_files'], unparsed=row['unparsed'],
             edits=row['edits'], targets=len(truth), **a['details'])
    for k in ('stack', 'symbol', 'file_line', 'diagnostic', 'class', 'qualified', 'file'):
        r[k] = pred['signals'][PRIMARY].get(k, 0)
    base = set(pred['order']['BM25'])
    for arm in ARMS:
        positions = pred['order'][arm]
        assert len(positions) == len(set(positions)) == 50
        r[arm] = ' '.join(str(positions.index(t) + 1 if t in positions else 51)
                          for t in sorted(truth))
        promoted = set(pred['promotions'][arm])
        r[arm + '_entries'] = len(set(positions) - base)
        r[arm + '_promotions'] = len(promoted)
        r[arm + '_promoted_targets'] = len(promoted & truth)
    return r


def run():
    rows = ledger()
    labels = read(P / 'labels.json')
    audit = {a['id']: a for a in labels}
    assert sorted(audit) == sorted(r['id'] for r in rows if r['status'] == 'ranked')
    coverage = defaultdict(lambda: defaultdict(Counter))
    pairs, releases = [], {}
    for r in rows:
        stage = coverage[r['project']]
        stage['blind'][r['status']] += 1
        if r['status'] != 'ranked':
            continue
        a = audit[r['id']]
        stage['label'][a['status']] += 1
        releases[urljar(r['coord'], r['version'])] = r['source']
        if 'later' in a:
            releases[urljar(r['coord'], a['version'])] = a['later']
        if a['status'] == 'proposal':
            stage['unconfirmed'][a['reason']] += 1
        if 'targets' in a:
            pairs.append(pair(r, a))
    save(OUT / 'coverage.json', dict(projects=coverage, labels_sha256=sha(canonical(labels)),
                                     ranked_rewound=sum(r['status'] == 'ranked' and r['edits'] > 0
                                                        for r in rows)))
    save(OUT / 'releases.json', releases)
    if not pairs:
        raise RuntimeError('No aligned cases')
    with (OUT / 'paired.csv').open('w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(pairs[0]), lineterminator='\n')
        writer.writeheader()
        writer.writerows(pairs)
    summary = report()
    save(OUT / 'summary.json', summary)
    for k, s in summary.items():
        print(k, s['n'], s['targets'], s['arms'][PRIMARY])


if __name__ == '__main__':
    run()
