"""Pure retrieval. Inputs are protocol, first failing log, production source and compiler index."""
from collections import Counter
import hashlib, json, math, re, time
from pathlib import Path

def sha(b):return hashlib.sha256(b).hexdigest()
def encode(x):return (json.dumps(x,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode()
def tokens(text):
    for word in re.findall('[A-Za-z0-9_]+',text):
        yield word.lower()
        for w in re.findall('[A-Z]+(?=[A-Z][a-z]|[^A-Za-z]|$)|[A-Z]?[a-z]+|[0-9]+|[A-Z]+',word):
            if w.lower()!=word.lower():yield w.lower()

def bm25(query,docs):
    n=len(docs)
    lengths=[sum(d.values()) for d in docs]
    avg=sum(lengths)/n
    df=Counter(w for d in docs for w in d.keys())
    idf={w:math.log1p((n-df[w]+.5)/(df[w]+.5)) for w in sorted(set(tokens(query)))}
    return [sum(weight*d[w]*2.2/(d[w]+1.2*(.25+.75*size/avg))
                for w,weight in idf.items() if w in d) for d,size in zip(docs,lengths)]

def scale(v):
    den=max(v) or 1
    return [x/den for x in v]

def diffuse(scores,adj):
    denom=sum(scores)
    seed=[s/denom if denom else 1/len(scores) for s in scores]
    v=seed
    for _ in range(30):
        dangling=sum(p for ns,p in zip(adj,v) if not ns)
        u=[(.35+.65*dangling)*x for x in seed]
        for ns,x in zip(adj,v):
            for j in sorted(ns):u[j]+=.65*x/len(ns)
        v=u
    return v

def block(text):
    lines=text.split('\n--- ',1)[0].splitlines()
    assert lines[0].startswith('--- ') and lines[1].strip()
    frames=[]; query=[]
    for line in lines:
        if line.strip().startswith('at '):
            if not line.strip().startswith('at com.google.gson.'):continue
            f=re.search(r'at ([\w.$]+)\.([\w$<>]+)\([^():]*:(\d+)\)',line)
            if f:frames.append((f[1],f[2],int(f[3])))
        if not line.strip().startswith('... '):query.append(line.strip())
    assert frames
    return '\n'.join(query),frames

def score(i):
    start=time.perf_counter()
    d=Path('buggy')/str(i)
    idx=Path('build/index')/str(i)
    assert not (idx/'errors.txt').read_text().strip()
    trace=(d/'trigger_tests.txt').read_bytes()
    query,frames=block(trace.decode())
    sources={str(p.relative_to(d/'main')):p.read_bytes() for p in sorted((d/'main').rglob('*.java'))}
    lines={p:data.decode().splitlines() for p,data in sources.items()}
    methods=[];docs=[];ids={};symbols=set()
    for row in (idx/'methods.tsv').read_text().splitlines():
        p,a,b,owner,name,mid=row.split('\t')
        a=int(a); b=int(b)
        assert mid not in ids and 1<=a<=b<=len(lines[p])
        ids[mid]=len(methods)
        symbols.add((owner,name))
        methods.append(dict(path=p,lo=a,hi=b,owner=owner,name=name,symbol=mid))
        snippet='\n'.join(lines[p][a-1:b])
        short=owner.split('.')[-1]
        term=short if name=='<init>' else name
        docs.append(Counter(tokens(snippet+(' '+short)*2+(' '+term)*4)))
    adj=[set() for _ in methods]
    for row in (idx/'calls.tsv').read_text().splitlines():
        a,b=row.split('\t')
        if a!=b and a in ids and b in ids:
            adj[ids[a]].add(ids[b]);adj[ids[b]].add(ids[a])
    prod=[f for f in frames if f[:2] in symbols]
    base=scale(bm25(query,docs))
    line_matches=set()
    for j,m in enumerate(methods):
        for depth,(owner,name,ln) in enumerate(prod,1):
            if (owner,name)==(m['owner'],m['name']):
                line_hit=m['lo']<=ln<=m['hi']
                if line_hit:line_matches.add(depth)
                base[j]+=(1+line_hit)/depth
    graph=[.70*b+.30*g for b,g in zip(scale(base),scale(diffuse(base,adj)))]
    for key,scores in [('text',base),('graph',graph)]:
        order=sorted(range(len(methods)),key=lambda j:(-scores[j],methods[j]['path'],methods[j]['lo'],methods[j]['symbol']))
        for rank,j in enumerate(order,1):
            methods[j][key]=rank
            methods[j][key+'_score']=round(scores[j],12)
    result=dict(id=i,query=query,trace_sha256=sha(trace),production_tree_sha256=sha(encode({p:sha(z) for p,z in sources.items()})),
                index_sha256=sha((idx/'methods.tsv').read_bytes()),calls_sha256=sha((idx/'calls.tsv').read_bytes()),
                production_frames=len(prod),aligned_frames=len(line_matches),edges=sum(map(len,adj))//2,
                connected=sum(bool(a) for a in adj),pool=len(methods),methods=methods)
    return result,time.perf_counter()-start

def main():
    out=Path('predictions');out.mkdir(exist_ok=True)
    evidence={p:sha(Path(p).read_bytes()) for p in ('Index.java','predict.py','PROTOCOL.md')}
    times={}
    for i in range(1,11):
        data,times[i]=score(i)
        p=out/f'{i}.json'
        p.write_bytes(encode(data));evidence[str(p)]=sha(p.read_bytes())
        print(i,*(data[k] for k in ('pool','edges','connected','production_frames','aligned_frames')))
    Path('build/scoring-times.json').write_bytes(encode(times))
    Path('SEAL.json').write_bytes(encode(evidence))

if __name__=='__main__':main()
