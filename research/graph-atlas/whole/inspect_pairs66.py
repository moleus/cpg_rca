"""Summarize verb pairs for already scored, directly edited producers without publishing identifiers from code."""
from collections import defaultdict
import csv
from hashlib import file_digest,sha256
from itertools import groupby
import lzma
import os
from pathlib import Path
import sys
import numpy as np

from whole.choice import HEADER
from whole.fit_audit import ROOT,table,indexed,save
from whole.prefix56 import digest
from whole.producers66 import key,PAIRED

BASE=ROOT/"producers66"


def inspect(wave,source,targets):
    expected=indexed(table(ROOT/"anchors60"/(wave+"-proofs.csv")))
    names=["production","all_role","all_deep_receiver","all_raw_exact","all_raw_methods"]
    columns=[HEADER.index(name) for name in names]
    ref=ROOT/wave/"export.sha256"
    if wave in ("twentieth","twentyfirst"):
        h,=[r.split()[0] for r in ref.read_text().splitlines() if r.endswith("/methods.tsv.xz")]
    else:
        h,=[r.split()[0] for r in Path("SHA256SUMS").read_text().splitlines() if r.endswith("  "+str(source))]
    with source.open("rb") as f:
        assert file_digest(f,"sha256").hexdigest()==h
    counts={(r["issue"],r["arm"]):set(map(int,r["markedIDs"].split()))
            for r in table(BASE/"counts"/(wave+".csv"))}
    with lzma.open(source,"rt",encoding="utf-8",newline="") as src:
        reader=csv.reader(src,delimiter="\t")
        assert next(reader)==HEADER
        for k,group in groupby(reader,lambda r:r[0]):
            if k not in targets:
                continue
            rows=list(group)
            assert sha256("".join("\t".join(r[:3])+"\n" for r in rows).encode()).hexdigest()==expected[k]["order"]
            attrs=np.full((5,len(rows)),-1,dtype="<i4")
            consumers=defaultdict(list)
            for i,r in enumerate(rows):
                if r[1].startswith("u"):
                    continue
                assert int(r[1])==i+1
                attrs[:,i]=[int(r[j]) for j in columns]
                prod,role,ordinary,exact,_=attrs[:,i]
                x=key(r[2])
                if prod==1 and (role>0 or ordinary>0 or exact>0) and x and x[1] in PAIRED:
                    consumers[x[2]].append((x[0],x[1],role,ordinary,exact))
            assert digest(attrs)==expected[k]["attributes"]
            for edit in targets.pop(k):
                i=int(edit["id"])
                path,verb,obj=key(rows[i-1][2])
                found=[r for r in consumers[obj] if verb in PAIRED[r[1]] and
                       (path==r[0] or len(set(obj))>=2)]
                assert found and (i in counts[k,"producer"])
                same=sum(path==r[0] for r in found)
                roots=sum(r[2]>0 for r in found)
                assert bool(same)==(i in counts[k,"file"])
                assert bool(len(found)-same)==(i in counts[k,"other"])
                assert bool(roots)==(i in counts[k,"root"])
                yield dict(wave=wave,issue=k,id=i,producer=verb,
                           consumers=" ".join(sorted({r[1] for r in found})),tokens=len(obj),
                           evidence=len(found),sameFile=same,otherFile=len(found)-same,direct=roots,
                           data=sum(r[3]>0 for r in found),line=sum(r[4]>0 for r in found),
                           before=edit["distant"],after=edit["producer"])
    assert not targets


if __name__=="__main__":
    assert __debug__
    matches=[]
    for file in sorted(BASE.glob("*-edits.csv")):
        wave=file.name.split("-")[0]
        targets=defaultdict(list)
        for r in table(file):
            if r["selected"]=="1":
                targets[r["issue"]].append(r)
        if targets:
            source=(Path(os.environ["M20" if wave=="twentieth" else "M21"])
                    if wave in ("twentieth","twentyfirst") else ROOT/wave/"methods.tsv.xz")
            matches.extend(inspect(wave,source,targets))
    save(Path(sys.argv[1]),matches)
    print("Selected edits with recovered pairs",len(matches))
