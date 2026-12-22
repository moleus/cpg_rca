"""Counts only. No raw text, paths or additional evidence enter the rankings."""
import html
import re
import sys
from collections import Counter
from whole.body_signal import observe
from whole.mass19 import read,save,ROOT
from whole.fourteenth_tables import sign
from atlas.ninth import pairs,descriptions,dest
from atlas.ninth_graph import observations
from atlas.check19 import family

GROUPS=("separate","related","legacy")
DIR=ROOT/"evidence"
CUTS=("first_both","first_log","first_frame","stack_only","prior")


def inputs():
    DIR.mkdir(exist_ok=True)
    text=descriptions()
    obs={r["issue"]:r for r in read(dest/"observations.csv")}
    opaque={r["issue"]:r for r in read(dest/"opaque.csv")}
    rows=[]
    assert len(text)==70 and text.keys()==obs.keys()==opaque.keys()==pairs.keys()
    for k,(logs,headers,frames) in zip(text,observe(list(text.values())),strict=True):
        raw=html.unescape(html.unescape(text[k]))
        rec=obs[k]
        seeds=observations(k,"all")
        earlier=observations(k,"prior")
        assert len(logs)==int(rec["lines"])
        assert seeds["anchors"][:6]==earlier["anchors"] and seeds["stack"][:10]==earlier["stack"]
        counts={c:int(v) for c,v in rec.items() if c not in ("issue","repo","dataset")}
        counts.update({"opaque_"+c:int(v) for c,v in opaque[k].items() if c not in ("issue","repo","dataset")})
        rows.append(dict(issue=k,repo=rec["repo"],family=family(k),**counts,
                         headers=len(headers),frame_records=len(frames),
                         elisions=len(re.findall(r"(?im)^[ \t]*(?:\.\.\.|…)\s*\d+\s+(?:more|common frames omitted)\b",raw)),
                         logger=len(seeds["anchors"]),stack=len(seeds["stack"]),positions=len(seeds["lines"]),
                         prior_removed=len(seeds["anchors"])+len(seeds["stack"])-len(earlier["stack"])-len(earlier["anchors"])))
    save(DIR/"observations.csv",rows)
    for group in GROUPS:
        s=[r for r in rows if r["family"]==group]
        print(group,len(s),{c:sum(r[c]>0 for r in s) for c in
              ("full_dates","timed_ids","elisions","frame_records","logger","stack","positions","prior_removed")})


def pair(rows,before,after):
    blocks=Counter()
    for r in rows:
        blocks[r["repo"]]+=r[after]-r[before]
    b=sum(x[before] for x in rows)
    a=sum(x[after] for x in rows)
    loss=sum(x[before]>x[after] for x in rows)
    gain=sum(x[before]<x[after] for x in rows)
    n=len(rows)
    assert a-b==gain-loss==sum(blocks.values())
    leave=[100*(a-b-blocks[x])/sum(r["repo"]!=x for r in rows) for x in blocks if len(blocks)>1]
    return dict(n=n,projects=len(blocks),full=b,cut=a,lost=loss,gained=gain,
                delta_pp=100*(a-b)/n if n else "",p_project=sign(blocks) if leave else "",
                omit_min_pp=min(leave) if leave else "",omit_max_pp=max(leave) if leave else "")


def integer(r,col):
    return int(r[col] or 0)


def effects():
    cases={r["issue"]:r for r in read(ROOT/"evaluation/cases.csv")}
    graphs={(r["issue"],r["view"]):r for r in read(ROOT/"graphs.csv")}
    prior={r["issue"]:r for r in read(ROOT/"prior-audit.csv")}
    rows=[]
    for o in read(DIR/"observations.csv"):
        k=o["issue"]
        c=cases[k]
        g=graphs[k,"all"]
        p=graphs[k,"prior"]
        assert o["family"]==c["family"] and o["repo"]==c["repo"]
        assert (g["anchors"],g["stack"],g["lines"])==(o["logger"],o["stack"],o["positions"])
        assert integer(g,"lines")==sum(integer(g,"extra_"+s) for s in ("absent","ambiguous","unique"))
        assert integer(g,"extra_deep_receiver_roots")<=integer(g,"visited_receiver")
        r=dict(issue=k,repo=c["repo"],family=c["family"],labeled=int(int(c["gold"])>0),
               full_root=int(integer(g,"extra_deep_receiver_roots")>0),
               full_path=int(int(c["receiver_targets"])>0))
        assert r["full_path"]==int(0<int(c["deep_receiver"])<=24)
        for cut in CUTS:
            if cut=="prior":
                seeds=integer(p,"extra_deep_receiver_roots")
                hit=int(int(prior[k]["receiver_targets"])>0)
            else:
                seeds=integer(g,"extra_"+cut+"_roots")
                hit=int(int(c[cut])>0)
            assert not hit or seeds>0
            r[cut+"_root"]=int(seeds>0)
            r[cut+"_path"]=hit
        rows.append(r)
    save(DIR/"coverage.csv",rows)
    summary=[]
    for family_name in GROUPS:
        for population in ("all","labeled"):
            s=[r for r in rows if r["family"]==family_name and (population=="all" or r["labeled"])]
            for cut in CUTS:
                for endpoint in ("path","root"):
                    view=cut+"_"+endpoint
                    base="full_"+endpoint
                    effect=pair(s,base,view)
                    summary.append(dict(family=family_name,group=population,cut_name=cut,endpoint=endpoint,**effect,
                        lost_with_root=sum(r[base]>r[view] and r[cut+"_root"] for r in s)))
    save(DIR/"effects.csv",summary)


if __name__=="__main__":
    assert __debug__
    {"inputs":inputs,"effects":effects}[sys.argv[2]]()
