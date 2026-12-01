"""Measure whether Java source neighbors add information to a fixed class shortlist."""
from collections import Counter, defaultdict
from pathlib import Path
import argparse
import json
import re
import subprocess

IDENT = re.compile(r'\b[A-Z][A-Za-z0-9_]*\b')
NOISE = re.compile(r'//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'', re.S)
ISSUE = re.compile(r'\b(?:CASSANDRA|HDFS|HADOOP|HBASE|ZOOKEEPER|MAPREDUCE)-\d+\b', re.I)


def git(repo, *args):
    return subprocess.check_output(['git', '-C', str(repo), *args], text=True, errors='replace')


def earlier_refs(repo):
    refs = {}
    lines = git(repo, 'log', '--no-merges', '--before=2018-01-01', '--format=%at%x09%P%x09%s')
    for line in lines.splitlines():
        fields = line.split('\t', 2)
        if len(fields) != 3 or not fields[1]:
            continue
        for match in ISSUE.findall(fields[2]):
            ref = (int(fields[0]), fields[1].split()[0])
            if match.upper() not in refs or ref < refs[match.upper()]:
                refs[match.upper()] = ref
    return {k: v[1] for k, v in refs.items()}


def observations(data):
    classes = Counter()
    for channel, field in [('parsed_traces','package_class'), ('parsed_logs','class')]:
        for item in data[channel].values():
            name = (item.get(field) or '').split('$')[0]
            if name:
                classes[name] += 1
    return classes


def source_scores(repo, ref, observed, pool):
    if not ref:
        return {}, []
    java = {}
    for path in git(repo, 'ls-tree', '-r', '--name-only', ref).splitlines():
        if path.endswith('.java') and not re.search(r'/(?:test|tests|examples?)/', '/'+path, re.I):
            java.setdefault(Path(path).stem, []).append(path)
    votes = Counter()
    witnesses = []
    for fqcn, count in observed.items():
        name = fqcn.split('.')[-1]
        paths = java.get(name, [])
        if '.' in fqcn:
            paths = [p for p in paths if p.endswith('/'+fqcn.replace('.', '/')+'.java')]
        if len(paths) != 1:
            continue
        path = paths[0]
        body = NOISE.sub(' ', git(repo, 'show', ref+':'+path))
        imports = set(re.findall(r'^\s*import\s+([\w.]+)\s*;', body, re.M))
        body = re.sub(r'^\s*(?:import|package)\s+[^;]+;', ' ', body, flags=re.M)
        names = set(IDENT.findall(body))
        for candidate in pool:
            dest = candidate.split('.')[0]
            if dest not in names or dest == name:
                continue
            targets = java.get(dest, [])
            linked = [x for x in targets if Path(x).parent == Path(path).parent or
                      any(x.endswith('/'+i.replace('.', '/')+'.java') for i in imports if i.endswith('.'+dest))]
            if len(linked) == 1:
                votes[candidate] += count
                witnesses.append([path, linked[0]])
    return votes, witnesses


def fuse(channels):
    result = Counter()
    for channel in channels:
        ordered = sorted(channel.values(), reverse=True)
        for k,v in channel.items():
            if v > 0:
                result[k] += 1/(61+ordered.index(v))
    return result


def summarize(rows, key):
    sums = Counter()
    for r in rows:
        scores=r[key]
        gold=set(x.casefold() for x in r['gold'])
        ranks=[]
        for g in gold:
            val=max((v for s,v in scores.items() if s.casefold()==g),default=0)
            if val:
                ranks.append(sum(x>=val for x in scores.values()))
        if ranks:
            sums['mrr']+=1/min(ranks)
        for k in (1,3,5):
            n=sum(i<=k for i in ranks)
            sums['ac'+str(k)]+=bool(n)
            sums['recall'+str(k)]+=n/len(gold)
    return {k:round(sums[k]/len(rows),5) for k in ('mrr','ac1','ac3','ac5','recall1','recall3','recall5')}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('data',type=Path)
    parser.add_argument('repo',type=Path)
    parser.add_argument('groups',nargs='+')
    args=parser.parse_args()
    refs=earlier_refs(args.repo)
    universe = sorted((args.data/'gt/Localization').glob('*.json'))
    out=[]
    for f in universe:
        if f.stem.split('-')[0] not in args.groups:
            continue
        pair=json.loads(f.read_text())['return']
        # A supplied retrieval list is a separate baseline, not a model prediction.
        pool=list(dict.fromkeys(pair['potential_root_cause']))
        issue=json.loads((args.data/'metaData'/f.name).read_text())['link'].rstrip('/').split('/')[-1].upper()
        obs=observations(json.loads((args.data/'parsed_logs_traces'/f.name).read_text()))
        direct={c:sum(n for fq,n in obs.items() if fq.split('.')[-1]==c.split('.')[0]) for c in pool}
        ref=refs.get(issue)
        graph,links=source_scores(args.repo,ref,obs,pool)
        seed={c:len(pool)-i for i,c in enumerate(pool)}
        out.append(dict(id=f.stem,parent=ref,links=links,gold=pair['real_root_cause'],
                        listed=seed,direct=fuse([seed,direct]),graph=fuse([seed,direct,graph])))
    if not out:
        raise ValueError('empty cohort')
    print('STUDY '+json.dumps(dict(cases=len(out),refs=sum(bool(r['parent']) for r in out),
          linked=sum(bool(r['links']) for r in out),scores={k:summarize(out,k) for k in ('listed','direct','graph')})))
    for r in out:
        print('INCIDENT '+json.dumps(r,separators=(',',':')))


if __name__=='__main__':
    main()
