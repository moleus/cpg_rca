"""One self-contained, offline reader of the public, count-only tables."""
import csv
import json
from math import fsum,isclose
from pathlib import Path

BASE=Path("whole/results/twentieth")


def read(name):
    with (BASE/(name+".csv")).open() as f:
        return list(csv.DictReader(f))


def report():
    assert __debug__ and (BASE/"orders.xz").exists()
    cases=read("evaluation/cases")
    tables=[]
    for name in ("line-quality","quality","root-counts","graphs","context/cases"):
        rows=[r for r in read(name) if r.get("view","all")=="all"]
        bykey={r["issue"]:r for r in rows}
        assert len(rows)==len(bykey)==39
        tables.append(bykey)
    overlap={(r["issue"],r["view"]):r for r in read("context/overlap") if r["model"]=="registered"}
    assert len(overlap)==39*11
    curves={}
    for point in read("context/depth-cases"):
        tag=(point["issue"],point["view"],int(point["cap"]))
        assert tag not in curves
        curves[tag]=[int(point["hit"]),float(point["matched"]),int(point["labels"]),int(point["reached"])]
    views=("both","log","stack_only","bracket","error")
    assert len(curves)==len(views)*39*24
    outside={r["issue"]:int(r["labels"]) for r in read("context/controls")
             if r["view"]=="both" and r["subset"]=="outside"}
    compact=[]
    for r in cases:
        k=r["issue"]
        l,q,s,g,c=(d[k] for d in tables)
        assert all(t["repo"]==r["repo"] for t in (l,q,s,g,c))
        assert c['both_path']==r['full_path'] and c['lines']==l['lines']
        x={c:r[c] for c in ("issue","repo","scope","distance")}
        for source,names in ((r,"panel primary audited gold pool mapped registered distant deep_bothcall deep_receiver full_path first_both_path stack_only_path"),
                             (l,"lines matched unique error_matched errors bracket_lines bracket_matched"),
                             (q,"distinct_ticks frame_records frame_elisions"),
                             (c,"log_path error_path error_stack_path first_line_path last_line_path "
                                "first_line_stack_path last_line_stack_path bracket_path bracket_stack_path "
                                "both_reachable log_reachable"),
                             (s,"logger stack"),(g,"extra_unique parsed methods siteUncertain sourceInvocations")):
            x.update({c:int(source[c]) for c in names.split()})
        for name in ("log","both","stack_only"):
            a=overlap[k,name]
            assert a["hit"]==r["registered_hit"] and a["path"]==c[name+"_path"]
            x[name+"_same"]=int(a["same"])
        x["outside_edit"]=outside[k]
        x["curve"]={name:[curves[k,name,i] for i in range(1,25)] for name in views}
        for points in x["curve"].values():
            assert all(h==int(m>0) and m<=x["outside_edit"] and 0<=z<=1 for h,z,m,w in points)
            assert all(all(a<=b for a,b in zip(pt,after)) for pt,after in zip(points,points[1:]))
        compact.append(x)
    assert len(compact)==len({r["issue"] for r in compact})==39
    summary=read("context/depth-curve")
    assert len(summary)==24*len(views)
    for record in summary:
        rows=[r["curve"][record["view"]][int(record["cap"])-1] for r in compact]
        assert all(isclose(fsum(r[j] for r in rows),float(record[name]),abs_tol=1e-11)
                   for j,name in enumerate(("observed","matched","visible","reached")))
    ref={r["group"]:r for r in read("evaluation/summary")}
    for name,subset in (("primary",[r for r in compact if r["panel"]]),("all",compact),
                        ("strict_audited",[r for r in compact if r["audited"] and r["primary"]])):
        a=ref[name]
        assert int(a["n"])==len(subset)
        assert all(int(a[metric])==sum(0<r[model]<=10 for r in subset)
                   for model,metric in (("registered","base"),("distant","alternative")))
    data=json.dumps(compact,ensure_ascii=True,separators=(",",":")).replace("<","\\u003c")
    html=Path("whole/report20.html.in").read_text()
    assert html.count("@@DATA@@")==1
    (BASE/"report.html").write_text(html.replace("@@DATA@@",data),encoding="utf-8")


if __name__=="__main__":
    report()
