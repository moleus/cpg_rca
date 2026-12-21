"""Independent reconstruction from Whole's unmodified structural dump."""
import gzip
import hashlib
import re
import sys
from collections import defaultdict, deque
from pathlib import Path

from .line_inputs import ROOT, SCRATCH, choice, fingerprint, keys, wave
from .ninth_graph import observations

MODES = ("raw_exact", "raw_methods", "deep_receiver")
LOG = "info warn error fatal trace debug log warning loginfo".split()
EXPR = "read write op literal local call".split()
OBS = "call read write throw guard op".split()


def read_dump(key, ref):
    methods, nodes, rev, role, archive = {}, {}, defaultdict(list), {}, {}
    edges = 0
    digest = hashlib.sha256()
    with gzip.open(SCRATCH/"dumps"/(key+".gz"), "rb") as f:
        for line in f:
            if line[:2] in (b"M\t", b"N\t", b"E\t", b"C\t"):
                digest.update(line)
            tag, raw, *cols = line.decode().rstrip("\n").split("\t")
            if tag == "D":
                assert digest.hexdigest() == ref["digest"] == raw
                break
            if tag == "C":
                continue
            i = int(raw)
            if tag == "M":
                assert i == len(methods)+1
                methods[i] = tuple(cols)
            elif tag == "N":
                assert i == len(nodes)+1
                path, ln, owner, op, name, decl = cols
                nodes[i] = (int(ln),int(owner),op,name,int(decl))
            elif tag == "E":
                rev[int(cols[0])].append((i,cols[1]))
                edges += 1
            elif tag == "R":
                assert cols[0] == methods[i][0] and i not in role
                role[i] = int(cols[7])
            elif tag == "Z":
                if i == 0:
                    ix = [cols.index(m) for m in MODES]
                else:
                    archive[i] = tuple(int(cols[j]) for j in ix)
            else:
                raise ValueError(tag)
        else:
            raise ValueError("missing digest")
        assert not f.read(1)
    for count, name in [(edges,"edges"),(len(nodes),"nodes"),(len(methods),"methods")]:
        assert count == int(ref[name])
    assert methods.keys() == role.keys()
    return methods,nodes,rev,role,archive


def seeds(key, ref, methods, nodes, role):
    obs = observations(key, "all")
    assert fingerprint(obs) == ref["roots_sha256"]
    index = defaultdict(list)
    for i,(name,_) in methods.items():
        path, span = name.rsplit(":",1)
        limits, method = span.split(" ",1)
        lo,hi = map(int,limits.split("-"))
        index[Path(path).stem,method].append((i,lo,hi))
    sites = defaultdict(set)
    for raw in set(obs["lines"]):
        stem, method, line = raw.split("\t")
        owners = [i for i,lo,hi in index[stem,method] if lo <= int(line) <= hi]
        if len(owners)==1:
            sites[owners[0]].add(int(line))
    log, exact, calls, frame = set(),set(),set(),set()
    for i,(ln,m,op,name,_) in nodes.items():
        if not m:
            continue
        if role[m]&1 and op=="call" and name.lower() in LOG:
            log.add(i)
        if op in ("call","throw"):
            if m in sites:
                calls.add(i)
            if role[m]&2:
                frame.add(i)
        if op in OBS and ln in sites.get(m,()):
            exact.add(i)
    for s,k in [(sites,"extra_matchedMethods"),(calls,"extra_rawCalls"),
                (exact,"extra_rawLines"),(frame,"frameCalls"),(log,"logs")]:
        assert len(s)==int(ref[k] or 0),(key,k,len(s),ref[k])
    return log,exact,calls,frame


def walk(mode, roots, nodes, rev, ref):
    queue = deque(sorted(roots))
    via = {i:(0,0,"seed") for i in queue}
    best = {}
    while queue:
        i = queue.popleft()
        d = via[i][0]
        _,owner,op,_,_ = nodes[i]
        if d and owner and op in EXPR:
            best.setdefault(owner,(d,i))
        if mode!="deep_receiver" and d>=24:
            continue
        for j,rel in reversed(rev.get(i,())):
            if j in via or rel in ("voidReceiver","indexedBuffer"):
                continue
            via[j] = (d+1,i,rel)
            queue.append(j)
    if ref is None:
        return best,via
    for field,v in [("roots",len(roots)),("nodes",len(via)),
                    ("maximum",max((d for d,_ in best.values()),default=0))]:
        assert v==int(ref["extra_"+mode+"_"+field] or 0)
    return best,via


def trace(key, ref, edits):
    methods,nodes,rev,role,archive = read_dump(key, ref)
    log,exact,calls,frame = seeds(key,ref,methods,nodes,role)
    roots = [s|log for s in (exact,calls,frame)]
    runs = [walk(m,r,nodes,rev,ref) for m,r in zip(MODES,roots)]
    summary = dict(issue=key,graph=ref["digest"],methods=len(methods),nodes=len(nodes),
                   edges=ref["edges"],log=len(log),line=len(exact),calls=len(calls),frame=len(frame))
    for mode,(best,via) in zip(MODES,runs):
        summary[mode] = len(best)
        summary[mode+"_visited"] = len(via)
    paths,targets = [],[]
    for i,(method,production) in methods.items():
        dist = tuple(best.get(i,(-1,0))[0] for best,_ in runs)
        assert dist==archive.get(i,(-1,)*3),(key,i,dist)
        if edits is None:
            continue
        edit = edits.pop((key,i),None)
        if edit:
            assert edit["method"]==method
            assert dist==tuple(int(edit["all_"+m]) for m in MODES)
        if not edit and dist[0]!=2:
            continue
        target = dict(issue=key,id=i,edited=int(edit is not None),production=production,
                      **dict(zip(MODES,dist)), isolated=int(dist==(2,-1,-1) and production=="1"))
        targets.append(target)
        if dist[0]<0:
            continue
        best,via = runs[0]
        j = best[i][1]
        chain = []
        while j:
            d,parent,rel = via[j]
            ln,m,op,name,decl = nodes[j]
            assert d==dist[0]-len(chain) and (d==0 or (j,rel) in rev[parent])
            chain.append(dict(issue=key,id=i,step=d,node=j,owner=m,line=ln,op=op,decl=decl,
                              edge=rel,to=parent,log=int(j in log),exact=int(j in exact),
                              raw_call=int(j in calls),frame_call=int(j in frame),
                              via_methods=runs[1][1].get(j,(-1,))[0],
                              via_receiver=runs[2][1].get(j,(-1,))[0]))
            j = parent
        assert chain[-1]["step"]==0 and chain[-1]["node"] in roots[0]
        if key=="EAGLE-491" and i==1189:
            write,field,read = chain
            assert [r["line"] for r in chain]==[60,36,114]
            assert [r["op"] for r in chain]==["write","instance","read"]
            assert read["decl"]==write["decl"]==field["node"]
            assert read["exact"] and not any(r["via_receiver"]>=0 for r in chain)
            owner = read["owner"]
            name = nodes[field["node"]][3]
            assert re.fullmatch(r"[a-zA-Z_$][a-zA-Z_$0-9]*", name)
            print("field",name,"role",role[owner],"owner",owner,
                  "calls/throws",[(j,nodes[j][0]) for j in sorted(frame|calls) if nodes[j][1]==owner],
                  "line roots",[(j,nodes[j][2]) for j in sorted(exact)
                                if nodes[j][:2]==(114,owner)])
        paths.extend(reversed(chain))
    return summary,targets,paths


if __name__ == "__main__":
    assert __debug__ and wave=="seventeenth"
    from .line_tables import check_seal, save
    assert len(sys.argv) in (2,3)
    edits = None
    if len(sys.argv)==3:
        check_seal(sys.argv[2])
        edits = {(r["issue"],int(r["id"])):r for r in choice.read(Path("results/seventeenth-edits.csv"))}
        assert len(edits)==24
    graphs = {r["issue"]:r for r in choice.read(ROOT/wave/"graphs.csv") if r["view"]=="all"}
    stats,selected,hops = [],[],[]
    for key in sorted(keys()):
        summary,targets,paths = trace(key,graphs[key],edits)
        stats.append(summary)
        selected.extend(targets)
        hops.extend(paths)
        print(key,summary["methods"],len(paths),flush=True)
    if edits is not None:
        assert not edits
        for name,rows in [("graphs",stats),("witnesses",selected),("hops",hops)]:
            save(name,rows)
