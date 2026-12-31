"""Secondary timestamp audit only. Excludes nothing from the frozen analysis."""
import csv
from datetime import datetime
import io
import json
from pathlib import Path
import subprocess
import sys
from zipfile import ZipFile

from acquire import BUNDLE, PRIVATE, persist


def requests(folder):
    records = json.loads((folder/'evaluated.json').read_text())
    with ZipFile(BUNDLE) as z:
        prefix = z.namelist()[0].split('/')[0]
        for r in records:
            if r['status'] != 'eligible':
                continue
            project = r['project']
            path = f'{prefix}/framework/projects/{project}/active-bugs.csv'
            rows = csv.DictReader(io.StringIO(z.read(path).decode()))
            target = next(x for x in rows if int(x['bug.id']) == r['bug'])
            assert target['revision.id.buggy'] == r['buggy']
            fixed = target['revision.id.fixed']
            api = f'repos/apache/commons-{project.lower()}/git/commits/{fixed}'
            yield dict(key=r['key'][:12],api=api,created=r['created'],buggy=r['buggy'])


def audit(folder, dates):
    out = []
    for r in requests(folder):
        row = dates.get(r['key'])
        if not row:
            out.append(dict(key=r['key'],status='unverified'))
            continue
        assert r['api'].endswith('/'+row['sha'])
        delta = datetime.fromisoformat(row['date'])-datetime.fromisoformat(r['created'])
        out.append(dict(key=r['key'],status='before' if delta.total_seconds()>0 else 'late',
                        direct_parent=r['buggy'] in row['parents'],lag_days=round(delta.total_seconds()/86400,4)))
    persist(folder/'audit.json',out)
    print(len(out),'checked, reports before fixes:',sum(r['status']=='before' for r in out),
          'buggy SHA is parent:',sum(r.get('direct_parent',False) for r in out))


if __name__ == '__main__':
    folder = PRIVATE/'replication' if '--replication' in sys.argv else PRIVATE
    if '--requests' in sys.argv:
        print(json.dumps({r['key']:r['api'] for r in requests(folder)}))
    elif '--input' in sys.argv:
        audit(folder,json.load(sys.stdin))
    else:
        # Optional recheck from a local machine with GitHub CLI access.
        dates = {}
        for r in requests(folder):
            data = json.loads(subprocess.check_output(['gh','api',r['api']]))
            dates[r['key']] = dict(sha=data['sha'],date=data['committer']['date'],
                                   parents=[p['sha'] for p in data['parents']])
        audit(folder,dates)
