"""Public-source transport, pinned dependencies and local-only caches."""
import hashlib
import io
import json
import re
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlencode, urlsplit
from zipfile import ZipFile, BadZipFile

P = Path('private')
P.mkdir(exist_ok=True)
OUT = Path('results')
OUT.mkdir(exist_ok=True)
B = 'b5c2b1388d312e16b798d3a7bc7eb018d737c756'
JIRA = 'https://issues.apache.org/jira/rest/api/2/search'
CENTRAL = 'https://repo.maven.apache.org/maven2/'
LOCKS = {
    'PROTOCOL.md': 'a549e2f66fa3b89e58417f2cb36eee62e9528039056d7b6cbc1a8d4b15a78a47',
    'private/b/acquire.py': '67342919cb5cb59ba8741b047e33fbb955546339ff7403acadcd0ec9a35abe2d',
    'private/b/predict.py': '9c8569860f07ca6487af27179a34a2cdb13bd042036882f56de805a339dd2e91',
    'private/b/retrieval.py': 'f65d1548b650ec32027497786a6840828380be5bb3b1fa3d93f9e90098cee84f',
    'private/b/labels.py': '5f4f97b827622784085ecc543d44860486203843866d19855d0ed56ccdcd1327',
}
UTC = timezone.utc


class Exclude(ValueError):
    """An expected data or transport exclusion, never arbitrary report text."""


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(obj):
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(',', ':')).encode()


def save(path, data):
    raw = json.dumps(data, sort_keys=True, ensure_ascii=False, indent=2).encode() + b'\n'
    tmp = path.with_suffix('.partial')
    tmp.write_bytes(raw)
    tmp.replace(path)


def read(path):
    return json.loads(path.read_bytes())


def check():
    for path, digest in LOCKS.items():
        if sha(Path(path).read_bytes()) != digest:
            raise RuntimeError('Unexpected input ' + path)


def projects():
    check()
    rows = re.findall(r'^\| ([A-Z]+) \| (.+?) \|$', Path('PROTOCOL.md').read_text(), re.M)
    return {p: coords.split() for p, coords in rows}


def date(value):
    return datetime.fromisoformat(value).astimezone(UTC)


def keyhash(key):
    return sha(('rcaj1|' + key).encode())


def get(url, limit=30_000_000):
    host = urlsplit(url).netloc
    assert host in {'issues.apache.org', 'repo.maven.apache.org'} and url.startswith('https://')
    paused = P / (host + '.paused')
    if paused.exists():
        raise Exclude('host_paused')
    time.sleep(.20)
    proc = subprocess.run(['curl', '-sS', '--max-time', '60', '--max-filesize',
                           str(limit), '--proto', '=https', '--write-out',
                           '\n%{response_code}|%header{last-modified}', url],
                          capture_output=True)
    raw, _, trailer = proc.stdout.rpartition(b'\n')
    code, _, modified = trailer.decode('ascii').partition('|')
    if code in ('401', '403', '429'):
        paused.write_text(code)
    if proc.returncode or code != '200':
        raise Exclude(f'http_{code}_curl_{proc.returncode}')
    return raw, modified


def search(query, fields, size=100, start=0, history=False):
    params = dict(jql=query, fields=fields, maxResults=size, startAt=start)
    if history:
        params['expand'] = 'changelog'
    raw, _ = get(JIRA + '?' + urlencode(params))
    data = json.loads(raw)
    assert data['startAt'] == start
    return data


def prefix(coord):
    group, artifact = coord.split(':')
    return CENTRAL + group.replace('.', '/') + '/' + artifact + '/'


def urljar(coord, version):
    return prefix(coord) + version + '/' + coord.split(':')[1] + '-' + version + '-sources.jar'


@lru_cache(None)
def versions(coord):
    path = P / (coord.replace(':', '_') + '.html')
    if not path.exists():
        path.write_bytes(get(prefix(coord))[0])
    pairs = re.findall(r'href="(\d+(?:\.\d+)+)/".*?</a>\s+(\d+-\d+-\d+ \d+:\d+)',
                       path.read_text())
    if not pairs:
        raise Exclude('missing_directory')
    return [(datetime.fromisoformat(stamp).replace(tzinfo=UTC), coord, v)
            for v, stamp in pairs]


def prior(project, created):
    available = [r for coord in projects()[project] for r in versions(coord)
                 if r[0] <= created - timedelta(days=7)]
    if not available:
        raise Exclude('no_prior_release')
    return max(available)


@lru_cache(None)
def source(coord, version):
    path = P / (coord.replace(':', '_') + '-' + version + '.jar')
    meta = path.with_suffix('.json')
    if not meta.exists():
        try:
            raw, stamp = get(urljar(coord, version))
            if not stamp:
                raise Exclude('unknown_source_date')
            published = parsedate_to_datetime(stamp).astimezone(UTC).isoformat()
            with ZipFile(io.BytesIO(raw)) as z:
                if sum(i.file_size for i in z.infolist()) > 100_000_000:
                    raise Exclude('source_limit')
                if len(z.namelist()) != len(set(z.namelist())):
                    raise Exclude('duplicate_member')
            path.write_bytes(raw)
            save(meta, dict(sha256=sha(raw), published=published))
        except (Exclude, BadZipFile) as e:
            save(meta, dict(error='bad_jar' if isinstance(e, BadZipFile) else str(e)))
    m = read(meta)
    if 'error' in m:
        raise Exclude(m['error'])
    assert sha(path.read_bytes()) == m['sha256']
    return path, m


def start():
    check()
    sys.path.insert(0, str((P / 'b').resolve()))
