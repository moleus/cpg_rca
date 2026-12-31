"""Small fixed panel. Network disabled by default, no ranking inputs or code execution."""
import argparse
import csv
from datetime import datetime, timedelta
from email.utils import parsedate_to_datetime
from hashlib import sha256
import io
import json
from pathlib import Path
import re
import subprocess
import time
from urllib.parse import urlencode, urlsplit

ROOT = Path(__file__).resolve().parents[3]
HOME = Path(__file__).resolve().parent
BASE = 'f8bb418fc3eeb514f4b1dfc1fdce8040470fe3e8'
PINS = {
    'AH': ('3fed99fd8ba45c0dee774f335ad544bf0c77df27', 'ah-label-mapper'),
    'AA': ('490a8fd5d06afcb60b99b902a7b334e2651c3478', 'aa-label-bounds'),
    'B': ('b5c2b1388d312e16b798d3a7bc7eb018d737c756', 'b-recall'),
    'J': ('917d77c4f2560f2e05ecb62642ae2f86cfce8710', 'j-recall-generalization'),
    'Q': ('4397ad99e1c164728deb8ecfb196c275a5873293', 'q-ground-truth'),
}
JIRA = 'https://issues.apache.org/jira/'
CENTRAL = 'https://repo.maven.apache.org/maven2/'
D4J = 'https://raw.githubusercontent.com/rjust/defects4j/8c16da8230843cdc918eaf4ddb449637f02b83c6/'
dt = datetime.fromisoformat
B_PANEL = ('Collections8', 'Compress15', 'Compress30')


def check(ok, message):
    if not ok:
        raise ValueError(message)


def digest(raw):
    return sha256(raw).hexdigest()


def read(pin, path):
    rev, directory = PINS[pin]
    return subprocess.check_output(['git', 'show', f'{rev}:experiments/2026-12-31/{directory}/{path}'],
                                   cwd=ROOT)


def rows(pin, path='results/paired.csv'):
    return list(csv.DictReader(io.StringIO(read(pin, path).decode())))


def releases(row, catalog):
    # Same join as chronology QA Y a3ca274485cc39210b19e078f6997230e5db0256.
    offsets = [int(row[k]) for k in ('pre_open_ms', 'open_attach_ms', 'attach_resolve_ms', 'resolve_post_ms')]
    pairs = []
    for old, meta in catalog.items():
        start = dt(meta['published'])
        opened = start + timedelta(milliseconds=offsets[0])
        if opened.year != int(row['opened']):
            continue
        end = start + timedelta(milliseconds=sum(offsets))
        for new, other in catalog.items():
            if old.rsplit('/', 2)[0] == new.rsplit('/', 2)[0] and dt(other['published']) == end:
                pairs.append((old, new, opened))
    check(len(pairs) == 1, 'release pair not unique')
    return pairs[0]


def panel():
    catalog = json.loads(read('J', 'results/releases.json'))
    selected = [r for r in rows('J') if r['cohort'] == 'confirmed']
    check(len({r['id'] for r in selected}) == len(selected) == 28, 'panel drift')
    return catalog, [(r, *releases(r, catalog)) for r in selected]


def get(cache, url, limit, stamp=None):
    check(url.startswith((JIRA, CENTRAL, D4J)), 'unexpected origin')
    host = urlsplit(url).netloc
    stop = cache / (host + '.stopped')
    check(not stop.exists(), 'host paused')
    time.sleep(.40)
    req = subprocess.run(['curl', '--silent', '--show-error', '--max-time', '45', '--proto', '=https',
                          '--max-filesize', str(limit), '--write-out', '\n%{response_code}|%header{last-modified}',
                          url], capture_output=True)
    data, _, trailer = req.stdout.rpartition(b'\n')
    code, _, modified = trailer.decode().partition('|')
    if code in ('401', '403', '429'):
        stop.write_text(code)
    check(req.returncode == 0 and code == '200', f'{host} HTTP {code}, curl {req.returncode}')
    if stamp:
        check(parsedate_to_datetime(modified) == dt(stamp), 'release time changed')
    return data


def bpatches(cache, fetch):
    manifest = csv.DictReader(io.StringIO(read('Q', 'inputs.tsv').decode()), delimiter='\t')
    entries = {item['key']: item for item in manifest}
    out = {}
    for case in B_PANEL:
        key = case + '.src.patch'
        f, entry = cache / key, entries[key]
        if fetch and not f.exists():
            data = get(cache, entry['source'], 4096)
            check(digest(data) == entry['sha256'], 'B patch drift')
            f.write_bytes(data)
        check(digest(f.read_bytes()) == entry['sha256'], 'B patch drift')
        out[case] = f.read_text()
    return out


def fetch_j(cache):
    # Only public timestamps, release names and attachment metadata.
    catalog, selected = panel()
    for i in range(0, len(selected), 7):
        group = selected[i:i+7]
        missing = [v for v in group if not (cache / (v[0]['id'] + '.diff')).exists()]
        if not missing:
            continue
        terms = []
        for r, old, new, when in missing:
            end = when + timedelta(minutes=1)
            terms.append(f'(project={r["project"]} AND created>="{when:%Y-%m-%d %H:%M}" '
                         f'AND created<"{end:%Y-%m-%d %H:%M}")')
        params = dict(jql=' OR '.join(terms), fields='created,resolutiondate,attachment,fixVersions',
                      maxResults=25)
        page = json.loads(get(cache, JIRA + 'rest/api/2/search?' + urlencode(params), 2_000_000))
        check(page['total'] == len(page['issues']), 'partial metadata')
        for r, old, new, when in missing:
            issue, = [item for item in page['issues']
                      if digest(('rcaj1|' + item['key']).encode())[:16] == r['id']]
            fields = issue['fields']
            resolved = dt(fields['resolutiondate'])
            check(dt(fields['created']) == when and issue['key'].split('-')[0] == r['project'],
                  'issue time drift')
            eligible = [a for a in fields['attachment'] if when < dt(a['created']) <= resolved
                        and a['filename'].lower().endswith(('.patch', '.diff'))]
            att = max(eligible, key=lambda a: (dt(a['created']), int(a['id'])))
            attached = dt(att['created'])
            check(attached - when == timedelta(milliseconds=int(r['open_attach_ms']))
                  and resolved - attached == timedelta(milliseconds=int(r['attach_resolve_ms']))
                  and new.split('/')[-2] in {v['name'] for v in fields['fixVersions']},
                  'attachment drift')
            url = att['content']
            check(url.startswith(JIRA + 'secure/attachment/' + att['id'] + '/')
                  and re.fullmatch(r'/jira/secure/attachment/\d+/[^/{}\[\]]+', urlsplit(url).path)
                  and '..' not in url and 0 < att['size'] <= 500000, 'unexpected patch')
            data = get(cache, url, att['size'])
            check(len(data) == att['size'] and b'\x00' not in data, 'patch size drift')
            (cache / (r['id'] + '.diff')).write_bytes(data)
        print('J patches', i + len(group), flush=True)
    for url in sorted({url for _, old, new, _ in selected for url in (old, new)}):
        meta = catalog[url]
        f = cache / (meta['sha256'] + '.jar')
        if not f.exists():
            check(url.startswith(CENTRAL) and url.endswith('-sources.jar'), 'unexpected source')
            data = get(cache, url, 8_000_000, meta['published'])
            check(digest(data) == meta['sha256'], 'source changed')
            f.write_bytes(data)
    print('J release snapshots', len(list(cache.glob('*.jar'))))


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('cache', type=Path)
    cli.add_argument('--fetch', action='store_true', required=True)
    args = cli.parse_args()
    args.cache.mkdir(parents=True, exist_ok=True)
    bpatches(args.cache, True)
    fetch_j(args.cache)
