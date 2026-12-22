"""Private structural replay for the ten development and four standalone snapshots."""
import gzip
import hashlib
import json
from collections import defaultdict,deque
from pathlib import Path

from routes_extract import RESULTS, read, sha

EXPR = set("read write op literal local call".split())
OBS = set("call read write throw guard op".split())
LOG = set("info warn error fatal trace debug log warning loginfo".split())
BLOCKED = {"voidReceiver","indexedBuffer"}
EXTRAS = ("deep_values","deep_receiver","raw_exact","raw_methods")


def chain(via,node):
    result = []
    while node:
        depth,prev,edge = via[node]
        result.append((node,edge))
        if prev:
            assert via[prev][0]+1==depth
        node = prev
    return result[::-1]


class Graph:
    def __init__(self,k,w,dumps,work):
        self.k,self.wave = k,w
        self.ref = ref = next(r for r in read(RESULTS/w/"graphs.csv") if r["view"]=="all" and r["issue"]==k)
        self.folder = work/("prospective-"+w)
        self.nodes = [None]
        self.methods,self.roles,self.arch,self.row = {},{0:0},{},{}
        self.rev = defaultdict(list)
        self.path_index = {}
        self.outgoing,self.incoming = defaultdict(list),defaultdict(list)
        h = hashlib.sha256()
        edges = 0
        with gzip.open(dumps/(k+".gz"),"rb") as f:
            for line in f:
                if line[:2] in (b"M\t",b"N\t",b"E\t",b"C\t"):
                    h.update(line)
                tag,v,*cols = line.decode().rstrip("\n").split("\t")
                if tag=="D":
                    assert h.hexdigest()==v==ref["digest"] and not f.read(1)
                    break
                i = int(v)
                if tag=="N":
                    path,ln,owner,op,name,decl = cols
                    assert i==len(self.nodes)
                    p = self.path_index.setdefault(path,len(self.path_index)+1)
                    self.nodes.append((int(ln),int(owner),op,name,int(decl),p))
                elif tag=="E":
                    self.rev[int(cols[0])].append((i,cols[1]))
                    edges+=1
                elif tag=="M":
                    assert i==len(self.methods)+1
                    self.methods[i] = tuple(cols)
                elif tag=="R":
                    assert cols[0]==self.methods[i][0] and i not in self.row
                    self.roles[i]=int(cols[7])
                    self.row[i]=tuple(map(int,cols[8:]))
                elif tag=="Z":
                    if i==0:
                        fields=[cols.index(n) for n in EXTRAS]
                    else:
                        self.arch[i]=tuple(int(cols[j]) for j in fields)
                else:
                    assert tag=="C"
                    target,site = map(int,cols)
                    self.outgoing[i].append((target,site))
                    self.incoming[target].append((i,site))
            else:
                raise ValueError("No structural digest")
        assert sum(map(len,self.outgoing.values()))==int(ref["methodEdges"])
        assert self.row.keys()==self.methods.keys()
        assert len(self.nodes)-1==int(ref["nodes"]) and edges==int(ref["edges"]) and len(self.methods)==int(ref["methods"])
        roots = json.loads(gzip.decompress((self.folder/"roots"/(k+".gz")).read_bytes()))
        assert sha(json.dumps(roots,sort_keys=True).encode())==ref["roots_sha256"]
        self.observed = set(roots["lines"])
        self.index()
        self.verify_stream("all")

    def index(self):
        names = defaultdict(list)
        self.identity = {}
        self.spans = {}
        for i,(key,production) in self.methods.items():
            path,suffix = key.rsplit(":",1)
            limits,name = suffix.split(" ",1)
            lo,hi = map(int,limits.split("-"))
            self.spans[i] = (path,lo,hi)
            pair = (Path(path).stem,name)
            self.identity[i] = pair
            names[pair].append((i,lo,hi))
        sites = defaultdict(set)
        for token in self.observed:
            stem,name,raw = token.split("\t")
            ln = int(raw)
            found=[i for i,lo,hi in names[stem,name] if lo<=ln<=hi]
            if len(found)==1:
                sites[found[0]].add(ln)
        self.sites = sites
        self.log,self.exact,self.frame,self.raw,self.calls = set(),set(),set(),set(),set()
        for i in range(1,len(self.nodes)):
            ln,m,op,name,_,_ = self.nodes[i]
            if not m:
                continue
            if op=="call" and self.roles[m]&1 and name.lower() in LOG:
                self.log.add(i)
            if op in ("call","throw"):
                if self.roles[m]&2:
                    self.frame.add(i)
                if m in sites:
                    self.calls.add(i)
            if op in OBS:
                if m in sites and ln in sites[m]:
                    self.raw.add(i)
                if self.roles[m]&2 and "\t".join((*self.identity[m],str(ln))) in self.observed:
                    self.exact.add(i)
        for s,c in ((self.log,"logs"),(self.frame,"frameCalls"),(self.raw,"extra_rawLines"),
                    (self.calls,"extra_rawCalls"),(self.exact,"exactFrameNodes")):
            assert len(s)==int(self.ref[c] or 0),(self.k,c,len(s),self.ref[c])

    def verify_stream(self,view):
        ref = self.ref if view=="all" else next(r for r in read(RESULTS/self.wave/"graphs.csv")
                                                if r["issue"]==self.k and r["view"]==view)
        src = (self.folder/("graphs-"+view)/(self.k+".all.tsv.gz")).read_bytes()
        assert sha(src)==ref["sha256"]
        trees = {3:{},4:{}}
        scores = {}
        for line in gzip.decompress(src).splitlines():
            if line.startswith((b"P\t3\t",b"P\t4\t")):
                _,v,point,parent,edge,_ = line.decode().split("\t",5)
                j,n,p = map(int,(v,point,parent))
                assert n not in trees[j]
                assert p==0 or (n,edge) in self.rev[p]
                trees[j][n]=(p,edge)
            elif line.startswith(b"R\t"):
                parts = line.decode().split("\t")
                i = int(parts[1])
                assert self.methods[i][0]==parts[2] and i==len(scores)+1
                scores[i] = tuple(map(int,parts[10:]))
                if view=="all":
                    assert self.row[i]==scores[i] and int(parts[9])==self.roles[i]
        assert line==b"D\t"+ref["digest"].encode() and ref["digest"]==self.ref["digest"]
        assert scores.keys()==self.methods.keys()
        if view=="all":
            self.trees = trees
            for v,roots in ((3,self.log),(4,self.log|self.exact)):
                assert {n for n,(p,e) in trees[v].items() if not p}==roots
                best,via = self.walk(roots)
                assert via.keys()==trees[v].keys()
                assert all(trees[v][i]==(p,edge) for i,(d,p,edge) in via.items() if p)
                for i,r in scores.items():
                    assert best.get(i,(-1,0))==r[2*v:2*v+2]
        else:
            assert view=="prior"
            self.prior_trees = trees
        return scores

    def roots(self,mode):
        if mode=="log":
            return self.log
        more = {"exact":self.exact,"raw_exact":self.raw,"raw_methods":self.calls,
                "deep_receiver":self.frame,"deep_values":self.frame,"values":self.frame,"receiver":self.frame}
        return self.log|more[mode]

    def walk(self,roots,cap=24,values=False):
        queue = deque(sorted(roots))
        via = {n:(0,0,"seed") for n in roots}
        best = {}
        while queue:
            n = queue.popleft()
            d = via[n][0]
            m,op = self.nodes[n][1:3]
            if d and m and op in EXPR:
                best.setdefault(m,(d,n))
            if cap is not None and d>=cap:
                continue
            for j,rel in reversed(self.rev.get(n,())):
                if j in via or rel in BLOCKED or (values and rel in ("receiver","unresolvedReceiver")):
                    continue
                via[j] = (d+1,n,rel)
                queue.append(j)
        return best,via

    def checked(self,mode):
        roots = self.roots(mode)
        best,via = self.walk(roots,None if mode.startswith("deep") else 24,mode in ("deep_values","values"))
        if mode in EXTRAS:
            for i in self.methods:
                assert best.get(i,(-1,0))[0]==self.arch.get(i,(-1,)*4)[EXTRAS.index(mode)],(self.k,i,mode)
            for field,n in (("roots",len(roots)),("nodes",len(via)),
                            ("maximum",max((d for d,_ in best.values()),default=0))):
                assert n==int(self.ref["extra_"+mode+"_"+field] or 0)
        else:
            col = dict(log=6,exact=8,values=0,receiver=2)[mode]
            for i in self.methods:
                assert best.get(i,(-1,0))==self.row[i][col:col+2]
        return best,via

    def method_walk(self):
        roots = {i for i,r in self.roles.items() if r}
        via = {i:(0,0,"seed") for i in roots}
        queue = deque(sorted(roots))
        while queue:
            i = queue.popleft()
            if via[i][0]>=24:
                continue
            for edges,rel in ((self.outgoing,"calls"),(self.incoming,"caller")):
                for t,site in reversed(edges.get(i,())):
                    if t not in via:
                        via[t] = (via[i][0]+1,i,rel)
                        queue.append(t)
        for i in self.methods:
            d = via.get(i,(-1,))[0]
            assert (d if d else -1)==self.row[i][14]
        return via
