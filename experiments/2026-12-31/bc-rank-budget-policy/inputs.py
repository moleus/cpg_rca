"""Read only pinned public rank tables and sample membership from Git."""
import csv
import gzip
import hashlib
import io
import json
import subprocess
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
AR = '530dfbb16b47e889134b2d63801b543c2fc09a90'
MANIFEST = 'experiments/2026-12-31/ar-paired-historical-audit/inputs.json'
MANIFEST_SHA = '6481de725d02f534ba7af881486aa76b6237451c933b7ecd6d75c1ed7467566c'
PIN = '4b5f19ba00faaa4528dde07045dc49c01e317493'
ARMS = {'beyond': ('flat', 'full'), 'prose': ('flattext', 'fulltext'),
        'control': ('shuffled', 'shufflefile')}
FAMILIES = {'activemq': 'activemq+artemis', 'artemis': 'activemq+artemis',
            'jackrabbit': 'jackrabbit+oak', 'oak': 'jackrabbit+oak'}
SAMPLES = ['LLM_CASES' + s + '.txt' for s in ('', '_2', '_3')]


def require(ok, why):
    if not ok:
        raise ValueError(why)


def git_bytes(ref, path):
    return subprocess.check_output(['git', '-C', str(HERE), 'show', ref + ':' + path])


def read_inputs():
    manifest = git_bytes(AR, MANIFEST)
    require(hashlib.sha256(manifest).hexdigest() == MANIFEST_SHA, 'AR manifest drift')
    meta = json.loads(manifest)
    payload = {}
    for name in SAMPLES + [f'results/ranks-sealed-{job}.csv.gz' for job in ARMS]:
        spec = meta[name]
        require(spec['commit'] == PIN, 'Revision drift')
        data = git_bytes(PIN, 'research/scale/' + name)
        require(len(data) == spec['bytes'] and hashlib.sha256(data).hexdigest() == spec['sha256'],
                'Object drift: ' + name)
        payload[name] = (gzip.decompress(data) if name.endswith('.gz') else data).decode('utf8')
    return payload


def unpack(payload):
    by_arm = {a: {} for arms in ARMS.values() for a in arms}
    projects = {}
    for job, arms in ARMS.items():
        reader = csv.DictReader(io.StringIO(payload[f'results/ranks-sealed-{job}.csv.gz']))
        require(reader.fieldnames == ['project', 'case', 'variant', 'rank'], 'Unexpected schema')
        for row in reader:
            arm, key, project = row['variant'], row['case'], row['project']
            if arm not in arms:
                continue
            require(key and project and projects.setdefault(key, project) == project, 'Project drift')
            require(key not in by_arm[arm], 'Duplicate row')
            r = row['rank']
            require(r == '' or (r.isdigit() and 0 < int(r) < 10**6), 'Bad rank')
            by_arm[arm][key] = int(r) if r else 0  # 0 denotes an explicitly blank field only
    require(len(projects) == 3824 and all(s.keys() == projects.keys() for s in by_arm.values()),
            'Missing or unmatched row')
    parts = [payload[n].split() for n in SAMPLES]
    obs = set().union(*parts)
    require(list(map(len, parts)) == [600, 600, 1475] and len(obs) == 2675
            and obs <= projects.keys(), 'Sample membership drift')
    keys = sorted(projects)
    ranks = {a: np.array([s[k] for k in keys]) for a, s in by_arm.items()}
    seen = np.array([k in obs for k in keys])
    absent = ranks['flat'] == 0
    require(all(np.array_equal(s == 0, absent) for s in ranks.values())
            and absent.sum() == 1106 and absent[seen].sum() == 561, 'Blank mismatch')
    p = np.array([projects[k] for k in keys])
    f = np.array([FAMILIES.get(v, v) for v in p])
    require(len(set(p)) == 29 and len(set(f)) == 27, 'Grouping drift')
    return ranks, seen, dict(project=p, family=f)
