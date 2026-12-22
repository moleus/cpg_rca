"""Exploratory measurement with the intake 18 log matcher, after the rank audit."""
import csv
import gzip
import json
from pathlib import Path
import subprocess
import sys
from whole.verify19 import OUT,keys,table
from whole.sensitivity19 import pvalue
from collections import Counter


def save(name,rows):
    file=OUT/"evidence"/(name+".csv")
    if not file.exists():
        with file.open("x") as f:
            w=csv.DictWriter(f,fieldnames=rows[0],lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
    assert table("evidence/"+name)==[{k:str(v) for k,v in r.items()} for r in rows]


def raw(work,run):
    out=[]
    cases=keys("evidence/observations")
    dest=work/"prospective-nineteenth"
    cmd="import sys;from atlas.intake18_quality import clip;clip(sys.argv[2])"
    for repo in sorted({r["repo"] for r in cases.values()}):
        if run:
            subprocess.run([sys.executable,"-B","-c",cmd,str(work),repo],check=True)
        for r in table("cuts-"+repo,dest):
            k=r["issue"]
            assert r["repo"]==cases[k]["repo"]==repo
            assert cases[k]["logger"]==r["baseline"] and cases[k]["lines"]==r["lines"]
            final=dict(family=cases[k]["family"],**r)
            if int(r["limit"])==128:
                cuts={}
                for view in ("short","first","no_stack","no_log"):
                    obs=json.loads(gzip.decompress((dest/"excerpt"/view/(k+".gz")).read_bytes()))
                    cuts[view]=len(obs["anchors"]),len(obs["stack"])
                assert cuts["no_log"]==(0,int(cases[k]["stack"]))
                assert cuts["no_stack"]==(int(r["baseline"]),0)
                assert cuts["short"][0]==int(r["prefix"])
            out.append(final)
    save("clipping",sorted(out,key=lambda r:(r["issue"],int(r["limit"]))))


def check():
    values=keys("evidence/clipping","issue","limit")
    cases=keys("evidence/observations")
    assert len(cases)==70 and len(values)==210
    for family in ("separate","related","legacy"):
        for limit in ("64","128","512"):
            rows=[values[k,limit] for k,r in cases.items() if r["family"]==family]
            counts=Counter()
            blocks=Counter()
            tail_blocks=Counter()
            for r in rows:
                assert r["repo"]==cases[r["issue"]]["repo"] and r["family"]==family
                d={k:int(v) for k,v in r.items() if k not in ("family","issue","repo")}
                assert d["lines"]>=d["accepted"] and d["baseline"]>=d["kept"]
                assert d["baseline"]+d["prefix_new"]==d["prefix"]+d["prefix_lost"]
                old=d["baseline"]>0
                present=d["baseline"]>d["prefix_lost"]
                tail=d["suffix_original"]>0
                tail_blocks[r["repo"]]+=tail-present
                counts.update(tail_reports=tail,tail_new=d["suffix_new"],tail_wins=tail and not present,
                              tail_losses=present and not tail,lines=d["lines"],accepted=d["accepted"],original=d["baseline"],preserved=d["baseline"]-d["prefix_lost"],
                              extra=d["prefix_new"],original_reports=old,preserved_reports=present,
                              lost_last=old and not present,all_recognized_loss=old and not present and d["accepted"]==d["lines"],
                              added_reports=not old and d["prefix"]>0,
                              substituted=old and not present and d["prefix"]>0,
                              no_accepted=not d["accepted"],tail_preserved=d["suffix_original"],
                              kept_if_unclipped=d["kept"])
                blocks[r["repo"]]+=present-old
            yield dict(family=family,limit=limit,n=len(rows),projects=len(blocks),**counts,p_project=pvalue(blocks),tail_p_project=pvalue(tail_blocks))


if __name__=="__main__":
    assert __debug__ and sys.argv[1:] in ([],["collect"],["run"])
    if sys.argv[1:]:
        import os
        raw(Path(os.environ["W"]),sys.argv[1]=="run")
    rows=list(check())
    save("clipping-summary",rows)
    for r in rows:
        print(r["family"],r["limit"],r["accepted"],r["lost_last"],r["all_recognized_loss"],r["p_project"])
