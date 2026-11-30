"""Find candidate pandas files using a pre-fix tree and the original issue."""
import argparse
import ast
from collections import Counter, defaultdict
import hashlib
import json
import math
import os
from pathlib import Path
import random
import re
import subprocess
from urllib.request import Request, urlopen

TOKEN = re.compile(r"[A-Za-z][A-Za-z_0-9]+")
PART = re.compile(r"[A-Z]+(?=[A-Z][a-z]|$)|[A-Z]?[a-z]+|[0-9]+")
STOP = set("the and for when with this from bug pandas true false code have using that from not class def return if else".split())
EXT = (".py", ".pyx", ".pxd", ".pxi", ".c", ".h", ".cpp")
BASE = "https://api.github.com/repos/pandas-dev/pandas/"


def words(s):
    out=[]
    for token in TOKEN.findall(s):
        pieces = [token.lower(), *(x.lower() for x in PART.findall(token))]
        out.extend(x for x in dict.fromkeys(pieces) if len(x)>1 and x not in STOP)
    return out


def git(repo, *args):
    return subprocess.check_output(["git","-C",str(repo),*args],text=True)


def api(path):
    req=Request(BASE+path,headers={"Authorization":"Bearer "+os.environ["GH_TOKEN"]})
    with urlopen(req, timeout=30) as resp:
        return json.load(resp)


def public_code(path):
    return path.startswith("pandas/") and path.endswith(EXT) and not any(
        p in {"tests","_testing","testing","conftest.py"} for p in Path(path).parts)


def bm25(query, counters):
    asked=Counter(words(query))
    n=len(counters)
    total=sum(c.total() for c in counters.values()) / n
    df=Counter()
    for c in counters.values():
        for term in asked:
            if c[term]: df[term]+=1
    scores={}
    for path,c in counters.items():
        score=0.
        for term,mult in asked.items():
            f=c[term]
            if f:
                idf=math.log1p((n-df[term]+.5)/(df[term]+.5))
                score+=min(2,mult)*idf*(2.2*f)/(f+1.2*(.25+.75*c.total()/total))
        scores[path]=score
    return scores


def module(path):
    return path[:-3].replace("/",".").removesuffix(".__init__")


def imports(sources):
    modules={module(p):p for p in sources if p.endswith(".py")}
    edges=defaultdict(set)
    unsupported=0
    for mod,path in modules.items():
        try:
            tree=ast.parse(sources[path])
        except SyntaxError:
            unsupported+=1
            continue
        parent=mod.split(".") if path.endswith("/__init__.py") else mod.split(".")[:-1]
        for node in ast.walk(tree):
            if isinstance(node,ast.Import):
                targets=[a.name for a in node.names]
            elif isinstance(node,ast.ImportFrom):
                prefix=parent[:len(parent)-node.level+1] if node.level else []
                base=".".join(prefix+([node.module] if node.module else []))
                targets=[base]+[(base+"."+a.name).strip(".") for a in node.names]
            else:
                continue
            for name in targets:
                dest=modules.get(name)
                if dest and dest!=path:
                    edges[path].add(dest)
    return edges,unsupported


def expand(scores, edges):
    # Keep whole tie groups, enforcing the ten-seed budget.
    positive=sorted((v for v in scores.values() if v>0), reverse=True)
    threshold=math.inf
    for v,n in sorted(Counter(positive).items(),reverse=True):
        if sum(x>=v for x in positive)>10:
            break
        threshold=v
    updated=scores.copy()
    for p,s in scores.items():
        neighbors=edges.get(p,set())
        if s<threshold or not neighbors:continue
        for n in neighbors:
            updated[n]+=.5*s/len(neighbors)
    return updated


def evaluate(scores,targets,sizes):
    ranks={p:sum(v>=scores[p] for v in scores.values()) if scores.get(p,0)>0 else None for p in targets}
    first=min((v for v in ranks.values() if v is not None),default=None)
    ordered=sorted((p for p,v in scores.items() if v>0),key=lambda p:(-scores[p],p))
    top=[p for p in ordered[:5] if sum(v>=scores[p] for v in scores.values())<=5]
    return {"first_gold_worst_tie":first,"ranks":ranks,"five_files":top,"bytes_in_five":sum(sizes[p] for p in top)}


def strip_locations(query):
    # Remove file paths and traceback frames, retaining user-facing API names.
    query=re.sub(r'(?im)^.*(?:File "[^"]+\.py"|Traceback \(most recent call last\)).*$'," ",query)
    return re.sub(r'(?:[\w.-]+/)+[\w.-]+\.(?:pyx?|pxd|h|c)\b', " ", query)



def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case_list",type=Path)
    parser.add_argument("repo",type=Path)
    parser.add_argument("output",type=Path)
    parser.add_argument("shard",type=int)
    args=parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    cases=json.loads(args.case_list.read_text())[args.shard::3]
    for case in cases:
        issue=api("issues/"+str(case["issue"]))
        merge=api("pulls/"+str(case["fix"]))["merge_commit_sha"]
        git(args.repo,"fetch","-q","--depth=2","origin",merge)
        parent=git(args.repo,"rev-parse",merge+"^1").strip()
        git(args.repo,"checkout","-q","--detach",parent)
        paths=[p for p in git(args.repo,"ls-files","pandas").splitlines() if public_code(p)]
        gold=sorted(set(paths)&set(git(args.repo,"diff","--name-only","--diff-filter=M",parent,merge).splitlines()))
        sources={p:(args.repo/p).read_text(errors="replace") for p in paths}
        sizes={p:len(s.encode()) for p,s in sources.items()}
        path_tokens={p:Counter(words(p)) for p in paths}
        content={p:Counter(words(src))+path_tokens[p] for p,src in sources.items()}
        edges,unsupported=imports(sources)
        perm=paths.copy()
        random.Random(261201).shuffle(perm)
        rename=dict(zip(paths,perm))
        shuffled={rename[p]:{rename[n] for n in neighbors} for p,neighbors in edges.items()}
        title=issue["title"]
        body=(issue["body"] or "").split("### Installed Versions")[0][:4000]
        if len(gold)==0:
            print("No modified existing production file",case,flush=True)
        methods={}
        for name,q in (("title",title),("report",title+" "+body),("without_paths",strip_locations(title+" "+body))):
            scores=bm25(q,content)
            for variant,arm in (("paths",bm25(q,path_tokens)),("text",scores),
                                ("imports",expand(scores,edges)),("shuffled",expand(scores,shuffled))):
                methods[name+"/"+variant]=evaluate(arm,gold,sizes)
        row={**case,"parent":parent,"merge":merge,"gold":gold,"title":title,"body_sha256":hashlib.sha256(body.encode()).hexdigest(),
             "files":len(paths),"source_bytes":sum(sizes.values()),"import_edges":sum(map(len,edges.values())),
             "unparsed_python":unsupported,"methods":methods}
        (args.output/f"{case['issue']}.json").write_text(json.dumps(row,indent=2))
        print("RCA_FILE_RESULT",json.dumps({**case,"files":len(paths),"n_gold":len(gold),
                                           "gold_paths":gold,"mentioned_gold_paths":[p for p in gold if p in body],
                                           "ranks":{k:v["first_gold_worst_tie"] for k,v in methods.items()}}),flush=True)


if __name__=="__main__":
    main()
