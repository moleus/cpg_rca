"""Static inference only. Inputs: adjacent Inspect.java, CLI source directory and output."""
import collections
import json
import math
import re
import subprocess
import sys
import time
from pathlib import Path
import yaml

BUDGET = 12
ARMS = 'TCAU'


def resources(root):
    def flatten(obj, prefix=''):
        if isinstance(obj, dict):
            for k, v in obj.items():
                yield from flatten(v, (prefix + '.' + k).lstrip('.'))
        elif isinstance(obj, str):
            yield prefix, obj
        else:
            raise ValueError('Only scalar string leaves are supported')

    for p in sorted(root.rglob('*')):
        if not p.is_file():
            continue
        data = p.read_text()
        if p.suffix == '.properties':  # restricted fixture grammar
            obj = dict(s.strip().split('=', 1) for s in data.splitlines()
                       if s.strip() and not s.lstrip().startswith(('#', '!')))
        elif p.suffix == '.yaml':
            obj = yaml.safe_load(data)
        elif p.suffix == '.json':
            obj = json.loads(data)
        else:
            raise ValueError(p)
        for k, v in flatten(obj):
            yield str(p.relative_to(root)), k, v


def facts(path):
    extractor = Path(__file__).with_name('Inspect.java')
    result = subprocess.run(['java', extractor, path/'App.java', path/'Api.java'],
                            capture_output=True, text=True)
    if result.returncode:
        raise RuntimeError(result.stderr)
    return [s.split('\t') for s in result.stdout.splitlines()]


def documents(rows, assets):
    docs = {}
    for ref, op, *data in rows:
        if op != 'doc':
            continue
        assert ref not in docs
        docs[ref] = f'{ref} {ref} {data[0]}'
    for ref, body in docs.items():
        # Give all arms the same adjacent resource vocabulary, both directions.
        for path, key, value in assets:
            if value == ref or f'"{path}"' in body or f'"{key}"' in body:
                docs[ref] += f' {path} {key} {value}'
    return docs


def links(rows, assets, docs):
    sources = []
    for src, op, *args in rows:
        if op == 'call':
            if args[0] not in docs:
                continue
            targets = [args[0]]
        elif op == 'read':
            targets = [v for path, k, v in assets if k == args[0]]
        elif op == 'open':
            targets = [v for path, k, v in assets if path == args[0] and k == 'renderer']
        elif op in ('dispatch', 'catch'):
            match = {'dispatch':'action', 'catch':'throw'}[op]
            targets = [ref for ref, tag, *x in rows if tag == match and x[0] == args[0]]
        elif op == 'inject':
            port, qualifier = args[0].split('|')
            targets = [ref for ref, tag, *x in rows if tag == 'bean' and x[0] == port
                       and x[2] == args[1] and (not qualifier or x[1] == qualifier)]
        elif op == 'dynamic':
            targets = []
        else:
            continue
        targets = sorted(set(targets).intersection(docs))
        if not targets:
            state = 'unresolved'
        elif op == 'inject' and not qualifier:
            state = 'unqualified'
        elif len(targets) > 1:
            state = 'conflict'
        elif op == 'call':
            state = 'static'
        else:
            state = 'single hypothesis'
        arms = {'static': 'CAU', 'single hypothesis': 'AU', 'unresolved': ''}.get(state, 'U')
        sources.append(dict(src=src, relation=op, args=args, targets=targets, state=state, arms=arms))
    return sorted(sources, key=lambda x:x['src'])


def tokenize(text):
    result = []
    for word in re.findall('[A-Za-z0-9_]+', text):
        parts = re.sub(r'(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])', ' ', word)
        parts = parts.lower().replace('_',' ').split()
        result.extend(parts)
        if len(parts) > 1:
            result.append(word.lower())
    return result


def chars(text):
    s = ' '.join(text.lower().split())
    return collections.Counter(s[i:i+n] for n in (3,4,5) for i in range(len(s)-n+1))


class Index:
    def __init__(self, docs):
        self.words = {k:collections.Counter(tokenize(d)) for k, d in docs.items()}
        self.mean = sum(c.total() for c in self.words.values()) / len(docs)
        words_df, grams_df = collections.Counter(), collections.Counter()
        for c in self.words.values():
            words_df.update(c.keys())
        for d in docs.values():
            grams_df.update(chars(d).keys())
        self.bm = {w:math.log(1+(len(docs)-df+0.5)/(df+0.5)) for w, df in words_df.items()}
        self.idf = {w:math.log((1+len(docs))/(1+df))+1 for w, df in grams_df.items()}
        self.vectors = {k:self.unit(d) for k,d in docs.items()}

    def unit(self, d):
        v = {w:n*self.idf[w] for w,n in chars(d).items() if w in self.idf}
        norm = math.sqrt(sum(x*x for x in v.values()))
        return {k:x/norm for k,x in v.items()}

    def score(self, query):
        tokens, vec = sorted(set(tokenize(query))), self.unit(query)
        bm, cos = {}, {}
        for ref, c in self.words.items():
            reg = 1.2*(0.25+0.75*c.total()/self.mean)
            bm[ref] = sum(self.bm[w]*c[w]*2.2/(c[w]+reg) for w in tokens if w in c)
            d = self.vectors[ref]
            cos[ref] = sum(x*d.get(w,0) for w,x in vec.items())
        b, g = max(bm.values()) or 1, max(cos.values()) or 1
        return {ref:0.7*bm[ref]/b + 0.3*cos[ref]/g for ref in bm}


def rank(scores, edges):
    order = sorted(scores, key=lambda x:(-scores[x], x))
    seeds = [m for m in order[:3] if scores[m]>0]
    result = dict(seeds=seeds, free={}, fixed={}, bonuses={})
    for arm in ARMS:
        bonuses = {}
        for e in edges:
            if arm not in e['arms'] or e['src'] not in seeds:
                continue
            src = e['src']
            boost = 0.90*scores[src]/(seeds.index(src)+1)
            for dst in e['targets']:
                bonuses[dst] = max(bonuses.get(dst,0), boost)
        result['bonuses'][arm] = bonuses
        for mode, pool in [('free',order), ('fixed',order[:BUDGET])]:
            result[mode][arm] = sorted(pool, key=lambda m:(-scores[m]-bonuses.get(m,0),m))[:BUDGET]
    result['evidence'] = {m:scores[m] for m in sorted(set().union(*result['free'].values()))}
    return result


def main(path, out):
    out.mkdir(parents=True)
    start = time.perf_counter()
    rows = facts(path)
    assets = list(resources(path/'assets'))
    queries = json.loads((path/'queries.json').read_text())
    parsed = time.perf_counter()
    docs = documents(rows, assets)
    index = Index(docs)
    indexed = time.perf_counter()
    edges = links(rows, assets, docs)
    linked = time.perf_counter()
    scores = {q['qid']: index.score(q['text']) for q in queries}
    scored = time.perf_counter()
    rankings = {qid:rank(s,edges) for qid,s in scores.items()}
    ranked = time.perf_counter()
    stats = dict(parse=parsed-start, index=indexed-parsed, extract=linked-indexed,
                 text=scored-linked, rank=ranked-scored)
    for name,obj in [('edges',edges), ('predictions',rankings), ('docs',docs), ('timing',stats)]:
        (out/(name+'.json')).write_text(json.dumps(obj, sort_keys=True, indent=2)+'\n')


if __name__ == '__main__':
    main(*map(Path,sys.argv[1:]))
