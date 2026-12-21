"""Reconcile each unlabelled all-view Whole stream before accepting P3/P4 evidence."""
import argparse
import gzip
import json
import re
import subprocess
from collections import Counter, defaultdict
from pathlib import Path

from stored_graphs import RESULTS, read, sha, streams, write

LINE = RESULTS/"line-transfer"
OUT = RESULTS/"routes"
WAVES = "ninth tenth eleventh twelfth thirteenth fourteenth fifteenth sixteenth seventeenth".split()
LINKS = ("decision","delivery")


def keyed(path):
    rows = read(path)
    out = {r["issue"]:r for r in rows}
    assert len(out)==len(rows)
    return out


def panel():
    data = keyed(LINE/"sources.csv")
    audit = keyed(LINE/"audit.csv")
    assert data.keys()==audit.keys() and len(data)==238
    assert [sum(r["wave"]==w for r in data.values()) for w in WAVES]==[32,41,44,19,6,75,8,3,10]
    return data


def load(lab,work17,wave,keys):
    if wave!="seventeenth":
        yield from streams(lab,wave,{(k,"all") for k in keys})
        return
    refs = {r["issue"]:r for r in read(RESULTS/wave/"graphs.csv") if r["view"]=="all"}
    for k in sorted(keys):
        r = refs[k]
        blob = (work17/"prospective-seventeenth/graphs-all"/(k+".all.tsv.gz")).read_bytes()
        assert sha(blob)==r["sha256"]
        yield r,gzip.decompress(blob)


def path(tree,tip):
    chain = []
    while tip:
        assert tip in tree and len(chain)<=24
        chain.append(tip)
        tip = tree[tip][0]
    return chain[::-1]


def extract(raw,g,s):
    assert g["issue"]==s["issue"] and g["view"]=="all"
    for a,b in [("methods","declarations"),("parsed","paths"),("parent","parent"),
                ("manifest","manifest"),("roots_sha256","roots")]:
        assert g[a]==s[b],(a,g[a],s[b])
    assert raw.endswith(b"D\t"+g["digest"].encode()+b"\n")
    methods,trees,stats,decl = [],{3:{},4:{}},{},defaultdict(list)
    files = set()
    for b in raw.splitlines():
        if b.startswith(b"F\t"):
            files.add(b.split(b"\t")[1])
        elif b.startswith(b"S\t"):
            _,name,n = b.decode().split("\t")
            assert name not in stats
            stats[name] = int(n)
        elif b.startswith(b"R\t"):
            v = b.decode().split("\t")
            idx = int(v[1])
            assert idx==len(methods)+1
            methods.append((idx,v[2],int(v[9]),int(v[16]),int(v[18])))
            decl[re.sub(r":(-?\d+)-(-?\d+) ",r":\1 ",v[2],count=1)].append(idx)
        elif b.startswith((b"P\t3\t",b"P\t4\t")):
            _,v,node,prev,edge,point = b.decode().split("\t",5)
            n = int(node)
            m = re.fullmatch(r"(\d+)@(.+\.java):(-?\d+)/([^/]+)/(.*)",point)
            assert m and m[1]==node and n not in trees[int(v)]
            trees[int(v)][n] = (int(prev),edge,m[4],m[2]+":"+m[3]+" "+m[5],int(m[3]))
    assert len(files)==int(s["paths"]) and len(methods)==stats["methods"]==int(g["methods"])
    for field in ("nodes","edges","visited_log","visited_exact","syntax","diagnostics"):
        assert stats[field]==int(g[field] or 0)
    base = dict(wave=s["wave"],issue=s["issue"])
    info = dict(**base,graph=g["digest"],compressed=g["sha256"],stream=sha(raw),
                methods=len(methods),paths=len(files),nodes=stats["nodes"],edges=stats["edges"],
                order=sha("".join(f"{i}\t{k}\n" for i,k,*_ in methods).encode()),
                roles=sha("".join(f"{i}\t{role}\n" for i,k,role,*_ in methods).encode()))
    details,marks = [],[]
    for v,t in trees.items():
        assert len(t)==stats["visited_log" if v==3 else "visited_exact"]
        degree = Counter()
        for n,(parent,edge,op,name,line) in t.items():
            assert 0<n<=stats["nodes"] and (parent==0 or parent in t)
            if not parent:
                degree["roots"]+=1
                degree["read"]+=op=="read"
            if edge=="return" and op=="result":
                degree["result"]+=1
        info.update({f"p{v}_{f}":value for f,value in
                     [("visited",len(t)),("roots",degree["roots"]),("read",degree["read"]),("results",degree["result"])]})
    for analyzer in LINKS:
        out = subprocess.check_output(["perl","atlas/"+analyzer+"_paths.pl"],input=raw).decode().splitlines()
        tag,digest,number,results,missing,ambiguous,accepted = out[0].split("\t")
        assert tag=="S" and digest==g["digest"] and int(number)==len(methods)
        assert int(results)==info["p3_results"]+info["p4_results"] and int(accepted)==len(out)-1
        for name,val in (("missing",missing),("ambiguous",ambiguous),("accepted",accepted)):
            info[analyzer+"_"+name]=int(val)
        for record in out[1:]:
            tag,v,idx,tip,kind,root,guard,returns,tail = record.split("\t")
            v,idx,tip,root,guard,returns = map(int,(v,idx,tip,root,guard,returns))
            t = trees[v]
            chain = path(t,tip)
            assert tag=="W" and decl[t[tip][3]]==[idx] and t[tip][1:3]==("return","result")
            assert chain==[root]+([guard] if guard else [])+list(map(int,tail.split(".")))
            assert returns==sum(t[n][1]=="return" for n in chain)
            assert analyzer!="delivery" or (v==4 and t[root][2]=="read")
            marks.append(dict(**base,analyzer=analyzer,mode=v,id=idx,tip=tip,kind=kind,
                              root=root,guard=guard,returns=returns,role=methods[idx-1][2],
                              nodes=" ".join(map(str,chain)),lines=" ".join(str(t[n][4]) for n in chain),
                              operations=" ".join(t[n][2] for n in chain),
                              edges=" ".join(t[n][1] for n in chain[1:])))
    return info,marks


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("lab",type=Path)
    parser.add_argument("work17",type=Path)
    parser.add_argument("scratch",type=Path)
    args = parser.parse_args()
    args.scratch.mkdir(parents=True,exist_ok=True)
    data = panel()
    checks,links = [],[]
    for w in WAVES[::-1]:
        keys = {k for k,s in data.items() if s["wave"]==w}
        remaining = {k for k in keys if not (args.scratch/(k+".json")).exists()}
        for g,raw in load(args.lab,args.work17,w,remaining):
            k = g["issue"]
            assert k in remaining
            info,marks = extract(raw,g,data[k])
            pending = args.scratch/(k+".tmp")
            pending.write_text(json.dumps([info,marks]))
            pending.replace(args.scratch/(k+".json"))
            print(w,k,info["methods"],len(marks),flush=True)
            del raw
        for k in sorted(keys):
            info,marks = json.loads((args.scratch/(k+".json")).read_bytes())
            assert info["issue"]==k and info["wave"]==w
            checks.append(info)
            links.extend(marks)
    assert len(checks)==238
    write(OUT/"inventory.csv",checks)
    write(OUT/"witnesses.csv",links)
    print("verified",len(checks),sum(r["methods"] for r in checks),len(links))


if __name__=="__main__":
    assert __debug__
    main()
