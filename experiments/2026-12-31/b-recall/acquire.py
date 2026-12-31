"""Read-only public input acquisition. Writes ONLY to the local private cache."""
import collections
import csv
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess
import time
from zipfile import ZipFile

PRIVATE = Path('private')
D4J = '8c16da8230843cdc918eaf4ddb449637f02b83c6'
PROJECTS = ('Lang', 'Math', 'Compress', 'Collections', 'Codec')
BUNDLE = PRIVATE / 'd4j.zip'
PROTOCOL = 'f4abcca0b590955926379fb3e6837f2c9035849779ddf14fc92db7a2c07078fe'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def persist(file, payload):
    file.write_text(json.dumps(payload, indent=2, ensure_ascii=False, sort_keys=True) + '\n')


def pick():
    assert sha(Path('PROTOCOL.md').read_bytes()) == PROTOCOL
    with ZipFile(BUNDLE) as z:
        assert z.comment.decode() == D4J
        for project in PROJECTS:
            name = next(n for n in z.namelist()
                        if n.endswith(f'/framework/projects/{project}/active-bugs.csv'))
            rows = csv.DictReader(io.StringIO(z.read(name).decode()))
            uniq = {}
            for r in sorted(rows, key=lambda x: int(x['bug.id'])):
                issue = r['report.id'].upper()
                if issue == 'LANG-747':
                    continue
                assert re.fullmatch('[A-Z]+-[0-9]+', issue)
                rev = r['revision.id.buggy']
                assert re.fullmatch('[0-9a-f]{40}', rev)
                uniq.setdefault(issue, dict(project=project, issue=issue, buggy=rev,
                                            bug=int(r['bug.id']), key=sha(('rcab1|'+issue).encode())))
            for item in sorted(uniq.values(), key=lambda x: x['key'])[:32]:
                yield item


def get(url, dst, limit=30_000_000):
    if dst.exists():
        return
    tmp = dst.with_suffix('.partial')
    p = subprocess.run(['curl', '--silent', '--show-error', '--location', '--max-time', '60',
                        '--max-filesize', str(limit), '--proto', '=https', '--proto-redir', '=https',
                        '--output', str(tmp), '--write-out', '%{response_code}', url],
                       capture_output=True, text=True)
    if p.returncode or p.stdout != '200':
        raise ValueError(f'http_{p.stdout}_curl_{p.returncode}')
    tmp.replace(dst)


PATCH = re.compile(r'(?im)^\s*(?:diff --git|@@ -\d+|--- [ab]/|\+\+\+ [ab]/|Index: .+\.java)'
                   r'|(?:/commit/|/commits/|[?&]h=)[a-f0-9]{7,40}\b'
                   r'|\b(?:proposed (?:fix|patch|solution)|suggested (?:fix|patch)|'
                   r'here(?: is|.s) (?:a|the|my) (?:fix|patch)|(?:attached|attaching) (?:a |the )?patch|'
                   r'fix (?:is|would be) to|to fix (?:this|it)|patch attached)\b')


def original(data):
    fields = data['fields']
    hist = data['changelog']
    if hist['startAt'] or len(hist['histories']) != hist['total']:
        raise ValueError('incomplete_history')
    values = {k: fields[k] or '' for k in ('summary', 'description')}
    edits = 0
    for change in sorted(hist['histories'], key=lambda x: int(x['id']), reverse=True):
        for item in reversed(change['items']):
            key = item['field'].lower()
            if key not in values:
                continue
            if (item['toString'] or '') != values[key] or 'fromString' not in item:
                raise ValueError('inconsistent_history')
            values[key] = item['fromString'] or ''
            edits += 1
    query = '\n'.join(values.values()).strip()
    if not query:
        raise ValueError('empty_query')
    if PATCH.search(query):
        raise ValueError('proposal_or_patch')
    return query, fields['created'], edits


def acquire():
    PRIVATE.mkdir(exist_ok=True)
    get(f'https://codeload.github.com/rjust/defects4j/zip/{D4J}', BUNDLE, 210_000_000)
    selected = list(pick())
    # Interleave projects by report hash so a transport error does not prefer one.
    selected.sort(key=lambda x: x['key'])
    print('selected', collections.Counter(r['project'] for r in selected), flush=True)
    counts = collections.Counter()
    start = time.monotonic()
    stop_hosts = set()
    for i, item in enumerate(selected):
        issue = item['issue']
        project = item['project']
        root = PRIVATE / issue
        root.mkdir(exist_ok=True)
        meta = root / 'fetch.json'
        if meta.exists():
            counts[json.loads(meta.read_text())['status']] += 1
            continue
        urls = {'jira':f'https://issues.apache.org/jira/rest/api/2/issue/{issue}?expand=changelog',
                'code':f"https://codeload.github.com/apache/commons-{project.lower()}/zip/{item['buggy']}"}
        item['urls'] = urls
        stage = 'jira'
        try:
            if stage in stop_hosts:
                raise ValueError('host_paused')
            get(urls[stage], root/'jira.json')
            raw = (root/'jira.json').read_bytes()
            data = json.loads(raw)
            if data['key'] != issue:
                raise ValueError('issue_redirect')
            query, created, edits = original(data)
            item.update(created=created, rewound=edits, query_sha=sha(query.encode()),
                        history_sha=sha(raw))
            (root/'query.txt').write_text(query)
            stage = 'code'
            if stage in stop_hosts:
                raise ValueError('host_paused')
            get(urls[stage], root/'code.zip')
            with ZipFile(root/'code.zip') as z:
                if z.comment.decode() != item['buggy']:
                    raise ValueError('snapshot_mismatch')
                item['snapshot'] = '%04d-%02d-%02dT%02d:%02d:%02dZ' % z.infolist()[0].date_time
            item.update(status='ready', zip_sha=sha((root/'code.zip').read_bytes()))
        except (ValueError, KeyError) as e:
            if re.match('http_(401|403|429)', str(e)):
                stop_hosts.add(stage)
            item['status'] = stage + '_' + str(e)[:70]
        persist(meta, item)
        counts[item['status']] += 1
        if (i+1) % 10 == 0 or i < 3:
            print(i+1, round(time.monotonic()-start,1), counts, flush=True)
        if 'jira' in stop_hosts:
            print('JIRA paused, no further requests', flush=True)
            break
        time.sleep(.25)
    print(counts, flush=True)


if __name__ == '__main__':
    acquire()
