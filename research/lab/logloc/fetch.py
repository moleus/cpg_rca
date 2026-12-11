"""Download the public LogLoc release, SWE-bench Verified and MULocBench; write cases.jsonl (no labels)
and labels.json (labels only, read by scoring only). Data are read as data, never executed."""
import csv
import hashlib
import io
import json
import sys
import tarfile
import urllib.request

import yaml

ZEN = 'https://zenodo.org/api/records/24171502/files/{}/content'
MD5 = {'data.tar.gz': 'e475f979ecc4bbdbf9f9e21aff00cd69', 'clew_code.tar.gz': 'cf667e7a40e6dcfdae09d036a65bf8da'}
SWE_ROWS = ('https://datasets-server.huggingface.co/rows?dataset=princeton-nlp/SWE-bench_Verified'
            '&config=default&split=test&offset={}&length=100')
MULOC = ('https://huggingface.co/datasets/somethingone/MULocBench/resolve/main/'
         'all_issues_with_pr_commit_comment_all_project_0922_only_Python.json')


def get(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'research-lab'})
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read()


def main(out_cases, out_labels):
    blobs = {}
    for name, md5 in MD5.items():
        b = get(ZEN.format(name))
        assert hashlib.md5(b).hexdigest() == md5, name
        blobs[name] = b
    with tarfile.open(fileobj=io.BytesIO(blobs['data.tar.gz'])) as t:
        rows = list(csv.DictReader(io.TextIOWrapper(t.extractfile('data/cases.csv'), encoding='utf-8')))
    desc = None
    with tarfile.open(fileobj=io.BytesIO(blobs['clew_code.tar.gz'])) as t:
        desc = yaml.safe_load(t.extractfile('src/logloc_airflow/issue_descriptions.yaml').read().decode())['descriptions']
    swe = {}
    for off in range(0, 500, 100):
        d = json.loads(get(SWE_ROWS.format(off)))
        for r in d['rows']:
            x = r['row']
            swe[x['instance_id']] = x
    mu = {}
    for e in json.loads(get(MULOC)):
        u = e.get('iss_html_url', '')
        mu[(e['organization'], e['repo_name'], u.rstrip('/').split('/')[-1])] = e
    cases, labels, miss = [], {}, []
    for r in rows:
        cid = r['case_id']
        labels[cid] = r['reference_functions'].split(' | ')
        base = dict(id=cid, partition=r['partition'], cluster=r['cluster'], source=r['source'])
        if r['sub_dataset'] == 'LogLoc-Airflow':
            if r['cluster'] not in desc:
                miss.append(cid)
                continue
            cases.append(dict(base, kind='desc', repo='apache/airflow', commit='2.10.5', text=desc[r['cluster']]))
        elif cid.startswith('swebv__'):
            iid = cid[len('swebv__'):]
            x = swe.get(iid)
            if not x:
                miss.append(cid)
                continue
            cases.append(dict(base, kind='issue', repo=x['repo'], commit=x['base_commit'], text=x['problem_statement']))
        else:
            _, org, rest = cid.split('__', 2)
            name, num = rest.rsplit('-', 1)
            e = mu.get((org, name, num))
            if not e:
                miss.append(cid)
                continue
            cases.append(dict(base, kind='issue', repo=f'{org}/{name}', commit=e['base_commit'],
                              text=(e.get('title') or '') + '\n' + (e.get('body') or '')))
    with open(out_cases, 'w') as f:
        for c in cases:
            f.write(json.dumps(c) + '\n')
    json.dump(labels, open(out_labels, 'w'))
    print('cases', len(cases), 'missing', len(miss), miss[:10])


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
