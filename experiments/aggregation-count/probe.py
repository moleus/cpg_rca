"""Measure four equivalent aggregation counts against independently counted input rows."""
from collections import Counter
import itertools
import json
import os
from pathlib import Path
import subprocess
from urllib.request import Request, urlopen

BASE = 'http://127.0.0.1:' + os.environ['PORT']
def request(method, path, body=None, raw=False):
    data = body.encode() if raw else json.dumps(body).encode() if body is not None else None
    content = 'application/x-ndjson' if raw else 'application/json'
    with urlopen(Request(BASE + path, data=data, method=method, headers={'Content-Type': content}), timeout=30) as reply:
        return json.load(reply)


def logs():
    return subprocess.check_output(['docker','logs','rca-os'], stderr=subprocess.STDOUT).splitlines()


def main():
    version = request('GET','/')['version']['number']
    request('PUT','/counts', {'settings': {'number_of_shards':1,'number_of_replicas':0,'refresh_interval':'-1'},
                             'mappings':{'properties':{'verb':{'type':'keyword'},'n':{'type':'integer'}}}})
    docs = [{'verb': v,'n':i} for i,v in enumerate(['get']*86+['delete']*52+['post']*45+['put']*43)]
    expected = Counter(d['verb'] for d in docs)
    lines = [line for d in docs for line in ('{"index":{}}',json.dumps(d))]
    bulk = request('POST','/counts/_bulk?refresh=true','\n'.join(lines)+'\n',True)
    if bulk['errors']:
        raise RuntimeError('failed to create fixture')
    rows = []
    before = len(logs())
    for mode,sibling in itertools.product(('breadth_first','depth_first'),(False,True)):
        agg = {'verbs':{'terms':{'field':'verb','size':2,'shard_size':2,'collect_mode':mode},
                        'aggs':{'all':{'filters':{'filters':[{'match_all':{}}]}}}}}
        if sibling:
            agg['minimum'] = {'min':{'field':'n'}}
        query = {'size':0,'aggs':agg}
        reply = request('POST','/counts/_search?request_cache=false',query)
        buckets = {b['key']:[b['doc_count'],b['all']['buckets'][0]['doc_count']]
                   for b in reply['aggregations']['verbs']['buckets']}
        correct = buckets == {k:[v,v] for k,v in expected.most_common(2)}
        rows.append(dict(mode=mode,sibling=sibling,observed=buckets,correct=correct,query=query))
    window = logs()[before:]
    Path('query-window.log').write_bytes(b'\n'.join(window))
    result = dict(version=version,expected=expected,tests=rows,log_lines=len(window),
                  docker_image=subprocess.check_output(['docker','inspect','--format','{{.Image}}','rca-os'],text=True).strip())
    Path('result.json').write_text(json.dumps(result,indent=2))
    print('COUNT ' + json.dumps({k:v if k!='tests' else [(t['mode'],t['sibling'],t['observed'],t['correct']) for t in v]
                                for k,v in result.items()}))
    failures = [(t['mode'], t['sibling']) for t in rows if not t['correct']]
    expected_failures = [('breadth_first', True)] if version == '2.14.0' else []
    if failures != expected_failures:
        raise AssertionError(f'Unexpected behavioral change on {version}: {failures}')



if __name__ == '__main__':
    main()
