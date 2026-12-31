"""Fixed cohort from issue metadata. Do not fetch patch bodies here."""
from collections import Counter
import re
from common import P, OUT, Exclude, date, keyhash, projects, read, save, search, start

PILOTS = {'IO-389', 'IO-279', 'IO-298', 'IO-348', 'IO-319', 'AVRO-280'}


def population(project):
    query = (f'project = {project} AND issuetype = Bug AND resolution = Fixed AND '
             'attachments is not EMPTY AND created>=2010-01-01 AND created<2021-01-01 '
             'ORDER BY key ASC')
    seen = set()
    eligible, counts = [], Counter()
    while True:
        page = search(query, 'created,resolutiondate,attachment', start=len(seen))
        if not page['issues'] and len(seen) < page['total']:
            raise RuntimeError('incomplete page')
        for issue in page['issues']:
            key = issue['key']
            assert key not in seen and re.fullmatch(project + r'-\d+', key)
            seen.add(key)
            if key in PILOTS:
                counts['pilot'] += 1
                continue
            fields = issue['fields']
            t0, t1 = fields['created'], fields['resolutiondate']
            patches = [a for a in fields['attachment'] if a['filename'].lower().endswith(
                ('.patch', '.diff')) and t1 and date(t0) < date(a['created']) <= date(t1)]
            if not patches:
                counts['no_dated_patch'] += 1
                continue
            a = max(patches, key=lambda a: (date(a['created']), int(a['id'])))
            if not 0 < a['size'] <= 500000:
                counts['size'] += 1
                continue
            if not a['content'].startswith('https://issues.apache.org/jira/secure/attachment/' +
                                           a['id'] + '/'):
                counts['unexpected_url'] += 1
                continue
            eligible.append(dict(project=project, key=key, opened=t0, resolved=t1,
                                 attached=a['created'], url=a['content'], size=a['size']))
        if len(seen) == page['total']:
            break
    chosen = sorted(eligible, key=lambda x: keyhash(x['key']))[:200]
    return dict(n=len(seen), exclusions=dict(counts), pool=len(eligible), chosen=chosen)


def collect():
    items = []
    summary = {}
    for p in projects():
        path = P / (p + '.sample.json')
        if not path.exists():
            save(path, population(p))
        data = read(path)
        summary[p] = {k: v for k, v in data.items() if k != 'chosen'}
        summary[p]['selected'] = len(data['chosen'])
        items.extend(data['chosen'])
        print(p, summary[p], flush=True)
    assert len(items) == len({r['key'] for r in items})
    save(OUT / 'frame.json', summary)
    save(P / 'attachments.json', {r['key']: r for r in items})
    # Strip the evaluation-only metadata before passing records to the blind stage.
    save(P / 'selected.json', [{k: r[k] for k in ('project', 'key', 'opened')}
                                for r in sorted(items, key=lambda x: keyhash(x['key']))])


def openings():
    from acquire import original
    from predict import GUARD
    selected = read(P / 'selected.json')
    counts = Counter()
    for i in range(0, len(selected), 25):
        batch = selected[i:i + 25]
        keys = [r['key'] for r in batch]
        output = P / f'opening-{i}.json'
        if not output.exists():
            cases = {}
            try:
                page = search('key in (' + ','.join(keys) + ')', 'created,summary,description',
                              history=True)
                issues = {x['key']: x for x in page['issues']}
            except Exclude as e:
                issues = {}
                problem = str(e)
            else:
                problem = 'missing_issue'
            for r in batch:
                key = r['key']
                if key not in issues:
                    cases[key] = dict(status=problem)
                    continue
                try:
                    query, opened, edits = original(issues[key])
                    assert opened == r['opened']
                    query = query.replace('\r\n', '\n').replace('\r', '\n')
                    if GUARD.search(query):
                        raise Exclude('proposal_or_scope_guard')
                    cases[key] = dict(status='ready', query=query, edits=edits)
                except ValueError as e:
                    cases[key] = dict(status=str(e))
            save(output, cases)
        cases = read(output)
        assert sorted(cases) == sorted(keys)
        counts.update(x['status'] for x in cases.values())
        print(i, counts, flush=True)


if __name__ == '__main__':
    start()
    collect()
    openings()
