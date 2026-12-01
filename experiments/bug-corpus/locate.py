"""One query per pre-fix rewind: only tokens added to actual diagnostic records."""
import argparse
from collections import Counter, defaultdict
import json
import math
from pathlib import Path
import random
import re
import subprocess
import tempfile
import time

ROOT=Path(__file__).resolve().parent


def tokens(s):
    s=re.sub(r'\b20\d\d[-/][\d :T+.Z/-]+'," ",s)
    s=re.sub(r'([a-z])([A-Z])',r'\1 \2',s)
    return [t.lower() for t in re.findall(r'[a-zA-Z]{2,}',s)]


def query(rows):
    a=Counter(tokens(" ".join(rows["normal"]["emitted_logs"])))
    b=Counter(tokens(" ".join(rows["incident"]["emitted_logs"])))
    return sorted((b-a).elements())


def scores(q,documents):
    asked=set(q)
    if not asked:
        return {}
    df=Counter()
    for doc in documents.values():
        df.update(asked.intersection(doc))
    n=len(documents)
    mean=sum(map(len,documents.values()))/max(n,1) or 1
    out={}
    for s,doc in documents.items():
        counts=Counter(x for x in doc if x in asked)
        val=sum(math.log1p((n-df[x]+.5)/(df[x]+.5))*2.2*f/
                (f+1.2*(.25+.75*len(doc)/mean)) for x,f in counts.items())
        if val>0:
            out[s]=val
    return out


def graph(nodes):
    # Approximation: a callee name must have exactly one definition in the caller's
    # directory. Cross-package calls and ambiguous receiver methods are omitted.
    names=defaultdict(list)
    for n in nodes:
        names[Path(n["File"]).parent,n["Name"]].append(n["ID"])
    edges=defaultdict(set)
    for n in nodes:
        for name in n["Calls"] or []:
            dest=names[Path(n["File"]).parent,name]
            if len(dest)==1 and dest[0]!=n["ID"]:
                edges[n["ID"]].add(dest[0])
    return edges


def expand(base,edges):
    values=sorted(base.values(),reverse=True)
    threshold=values[min(len(values),5)-1] if values else math.inf
    seeds=[s for s,v in base.items() if v>=threshold]
    if len(seeds)>5:
        seeds=[s for s in seeds if base[s]>threshold]
    adj=defaultdict(set)
    for s,targets in edges.items():
        for t in targets:
            adj[s].add(t)
            adj[t].add(s)
    out=base.copy()
    for s in seeds:
        for t in adj[s]:
            out[t]=out.get(t,0)+.6*base[s]/len(adj[s])
    return out


def gold(repo,case,nodes):
    diff=subprocess.check_output(["git","-C",str(repo),"diff","--unified=0",case["before"],case["after"],"--","*.go"],text=True)
    file=None
    files,methods=set(),set()
    for l in diff.splitlines():
        if l.startswith("--- "):
            file=l[4:].removeprefix("a/")
        m=re.match(r"^@@ -(\d+)(?:,(\d+))? ",l)
        if m and file and not file.endswith("_test.go") and file!="/dev/null":
            files.add(file)
            start=int(m[1])
            end=start+max(1,int(m[2] or 1))-1
            for n in nodes:
                if n["File"]==file and n["Start"]<=end and n["End"]>=start:
                    methods.add(n["ID"])
    return sorted(files),sorted(methods)


def metric(values,targets):
    ranks={s:sum(v>=values[s] for v in values.values()) if s in values else None for s in targets}
    return {"found":sum(r is not None for r in ranks.values()),"candidates":len(values),
            "first_strict_rank":min((r for r in ranks.values() if r is not None),default=None),
            "ranks":ranks}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo",type=Path)
    parser.add_argument("observed",type=Path)
    args=parser.parse_args()
    args.repo=args.repo.resolve()
    data=json.loads(args.observed.read_text())
    case=data["case"]
    subprocess.run(["git","-C",str(args.repo),"checkout","-q","--detach",case["before"]],check=True)
    tick=time.monotonic()
    with tempfile.TemporaryDirectory() as tmp:
        binary=Path(tmp)/"indexer"
        subprocess.run(["go","build","-o",str(binary),str(ROOT/"index.go")],cwd=tmp,check=True)
        index=json.loads(subprocess.check_output([binary,args.repo],text=True))
    nodes=index["methods"]
    nfile={n["ID"]:n["File"] for n in nodes}
    lines={}
    docs={}
    for n in nodes:
        p=n["File"]
        if p not in lines: lines[p]=(args.repo/p).read_text(errors="replace").splitlines()
        docs[n["ID"]]=tokens("\n".join(lines[p][n["Start"]-1:n["End"]]))
    literals={n["ID"]:tokens(" ".join(n["Literals"] or [])) for n in nodes}
    edges=graph(nodes)
    ids=sorted(docs)
    perm=ids.copy()
    random.Random(261201).shuffle(perm)
    rename=dict(zip(ids,perm))
    fake={rename[k]:{rename[v] for v in x} for k,x in edges.items()}
    terms=query(data["versions"]["before"]["rows"])
    lex=scores(terms,docs)
    anchors=scores(terms,literals)
    arms={"text":lex,"literals":anchors,"graph":expand(anchors,edges),"shuffled":expand(anchors,fake),
          "normal_self":scores(query({"normal":data["versions"]["before"]["rows"]["normal"],
                                      "incident":data["versions"]["before"]["rows"]["normal"]}),docs)}
    files,methods=gold(args.repo,case,nodes)
    assert files and methods, (files,methods)
    results={}
    for name,ranking in arms.items():
        by_file={}
        for node,score in ranking.items():
            f=nfile[node]
            by_file[f]=max(score,by_file.get(f,0))
        results[name]={"file":metric(by_file,files),"method":metric(ranking,methods)}
    output=dict(name=data["name"],query=terms,files=index["files"],methods=len(nodes),
                directed_edges=sum(map(len,edges.values())),elapsed_s=round(time.monotonic()-tick,3),results=results)
    (args.observed.parent/"rank.json").write_text(json.dumps(output,indent=2))
    print("BUG_RANK",json.dumps(output))


if __name__=="__main__":
    main()
