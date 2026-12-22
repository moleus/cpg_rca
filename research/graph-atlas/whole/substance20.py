"""Conservative post-score check of direct declaration and body token changes."""
import csv
from collections import Counter
import gzip
from itertools import groupby
import lzma
from pathlib import Path
import subprocess
import sys
import numpy as np
from atlas.ninth import pairs, dest, wave, write_csv
from atlas.variable_inputs import artifact
from atlas.data import root
from atlas.substance import ts,parser,query,fingerprint
from atlas.target_paths import production_for
from whole.choice import HEADER,labels_for
from whole.source import prod

BASE=Path("whole/results/twentieth")


def analyze(raw,path):
    tree=parser.parse(raw)
    methods={}
    fields=Counter()
    for node in ts.QueryCursor(query).captures(tree.root_node).get("m",[]):
        if node.type in {"field_declaration","constant_declaration"}:
            fields[fingerprint(node)]+=1
            continue
        name=node.child_by_field_name("name")
        if not name:
            continue
        lo,hi=node.start_point.row+1,node.end_point.row+1
        key=f"{path}:{lo}-{hi} "+name.text.decode(errors="replace")
        body=node.child_by_field_name("body")
        methods.setdefault(key,[]).append((fingerprint(node),fingerprint(body) if body else None))
    return methods,fields,int(tree.root_node.has_error)


def measure(k,rows):
    data=pairs[k]
    direct=set(artifact(data,"remote")["gold"])
    repo=data["repo"]
    def git(*args):
        return subprocess.check_output(["git","-C",root/(repo+".git"),*args])
    pre,post=data["parent"],data["fix"]
    files=git("diff","--no-renames","--diff-filter=M","--name-only","-z",pre,post).decode().split("\0")
    selected=[p for p in files if p and production_for(wave,prod)(p)]
    assert len(selected)==int(data["files"])
    states={}
    added=removed=errors=0
    for path in selected:
        a,x,e=analyze(git("show",pre+":"+path),path)
        b,y,f=analyze(git("show",post+":"+path),path)
        added+=sum((y-x).values())
        removed+=sum((x-y).values())
        errors+=e+f
        after={m for group in b.values() for m,_ in group}
        bodies={h for group in b.values() for _,h in group if h is not None}
        for key in direct&a.keys():
            if len(a[key])!=1 or e or f:
                states[key]="uncertain"
                continue
            (m,h),=a[key]
            if m in after:
                states[key]="same"
            elif h is None:
                states[key]="no_body"
            elif h in bodies:
                states[key]="same_body"
            else:
                states[key]="body_absent"
    for key in direct:
        states.setdefault(key,"uncertain")
    assert set(states)==direct
    counts=Counter(states.values())
    result=dict(issue=k,repo=repo,labels=len(direct),added_fields=added,removed_fields=removed,
                parse_errors=errors,**{n:counts[n] for n in ("same","no_body","same_body","body_absent","uncertain")})
    methods=[r[2] for r in rows]
    hits=np.flatnonzero(labels_for(methods,direct))
    with np.load(dest/"reproduced"/(k+".npz"),allow_pickle=False) as io:
        for model in ("registered","distant"):
            ranks=io[model]
            group=[states[methods[i]] for i in hits if ranks[i]<=10]
            result[model+"_hits"]=len(group)
            result[model+"_body_absent"]=group.count("body_absent")
    return result


if __name__=="__main__":
    assert __debug__ and wave=="twentieth"
    assert (dest/"replay.commit").read_text().strip()==sys.argv[2]
    with lzma.open(BASE/"methods.tsv.xz","rt") as f:
        reader=csv.reader(f,delimiter="\t")
        assert next(reader)==HEADER
        result=[measure(k,list(group)) for k,group in groupby(reader,lambda r:r[0])]
    assert len(result)==39 and {r["issue"] for r in result}==pairs.keys()
    write_csv(BASE/"substance.csv",result)
