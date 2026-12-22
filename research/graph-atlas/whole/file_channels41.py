"""Descriptive decomposition of precomputed file ranks. No new model selection."""
from collections import Counter
import itertools
from pathlib import Path
import sys
from whole import evidence_bridge as bridge
from whole.fit_audit import ROOT,table,save,sign

OUT=ROOT/"file-channels41"
VIEWS=("selected","plus_frame","plus_throw","diagnostic")
EXTRA={"quality/jira/frame_names.csv":"2bdcd28a1a7c26a5d3bb8776018154fde5311c64a52040296c6899aace8b5a26",
       "quality/jira/inventory.csv.gz":"d76c00c5ef25d03669b7d96a8b36c0e5fdf33ea94c0b12343bc8c10e74745362"}


def extract(root):
    bridge.PINS.update(EXTRA)
    catalog=bridge.read(root,"quality/catalog.csv")
    votes=bridge.read(root,"quality/jira/votes.csv",True)
    ranks=bridge.read(root,"quality/jira/ranks.csv")
    names=bridge.read(root,"quality/jira/frame_names.csv")
    index=bridge.read(root,"quality/jira/inventory.csv.gz")
    rows=[]
    for k,r in sorted(ranks.items()):
        if r["split"] not in ("test","fresh"):
            continue
        meta=index[k]
        assert meta["split"]==r["split"] and meta["repo"]==r["repo"]==catalog[k]["repo"]
        assert (k in names)==bool(int(meta["frames"]))
        match=names[k]["frame_match"] if k in names else "0"
        row=dict(issue=k,repo=r["repo"],frames=int(meta["frame_lines"])>0,exceptions=int(meta["throw_out"])>0,
                 name=int(match),one=int(meta["events"])==1)
        for tag in ("bm25","anchor","caller","flow"):
            bits=[]
            for view in VIEWS:
                v=votes[k,view]
                assert v["repo"]==r["repo"] and v["bm25"]==r[view]
                bits.append(str(int(0<int(v[tag])<=10)))
            row[tag]="".join(bits)
        rows.append(row)
    assert len(rows)==2060 and len(votes)==4*len(rows)
    OUT.mkdir(exist_ok=True)
    save(OUT/"patterns.csv",rows)


def main():
    rows=table(OUT/"patterns.csv")
    assert len(rows)==len({r["issue"] for r in rows})==2060
    groups={"all":rows,"named":[r for r in rows if int(r["name"])],
            "unnamed":[r for r in rows if not int(r["name"])],
            "frame_other":[r for r in rows if r["frames"]=="True" and not int(r["name"])],
            "without_frame":[r for r in rows if r["frames"]=="False"],
            "both_available":[r for r in rows if r["frames"]==r["exceptions"]=="True"],
            "one":[r for r in rows if r["one"]=="True"],
            "multiple":[r for r in rows if r["one"]=="False"]}
    assert [len(groups[g]) for g in ("named","frame_other","without_frame")]==[981,397,682]
    histogram=[]
    effects=[]
    for group,part in groups.items():
        def measure(name,fn):
            changes=Counter()
            diff=[]
            for r in part:
                d=fn(r)
                changes[r["repo"]]+=d
                diff.append(d)
            net=sum(diff)
            effects.append(dict(group=group,comparison=name,n=len(part),projects=len(changes),
                positive=sum(d>0 for d in diff),negative=sum(d<0 for d in diff),
                net=net,delta_pp=f"{100*net/len(part):.4f}",p_project=sign(changes),
                positive_projects=sum(d>0 for d in changes.values()),
                negative_projects=sum(d<0 for d in changes.values()),
                min_drop=min(net-d for d in changes.values()),max_drop=max(net-d for d in changes.values())))
        for tag in ("bm25","anchor","caller","flow"):
            hist=Counter(r[tag] for r in part)
            assert all(len(s)==4 and set(s)<=set("01") for s in hist)
            for x in itertools.product("01",repeat=4):
                pattern="".join(x)
                histogram.append(dict(group=group,method=tag,pattern=pattern,n=hist[pattern]))
            for i,j in ((0,1),(0,2),(0,3),(1,3),(2,3)):
                measure(f"{tag}_{VIEWS[i]}_to_{VIEWS[j]}",lambda r:int(r[tag][j])-int(r[tag][i]))
            measure(tag+"_interaction",lambda r:int(r[tag][3])-int(r[tag][2])-int(r[tag][1])+int(r[tag][0]))
        for i,v in enumerate(VIEWS):
            for m in ("caller","flow"):
                measure(v+"_"+m+"_vs_anchor",lambda r:int(r[m][i])-int(r["anchor"][i]))
        measure("change_in_caller_vs_anchor",lambda r:int(r["caller"][3])-int(r["anchor"][3])
                -int(r["caller"][0])+int(r["anchor"][0]))
    save(OUT/"counts.csv",histogram)
    save(OUT/"effects.csv",effects)
    print("verified",len(rows),"issues",len(histogram),"pattern cells",len(effects),"contrasts")


if __name__=="__main__":
    assert __debug__ and len(sys.argv) in (1,2)
    if len(sys.argv)==2:
        extract(Path(sys.argv[1]))
    main()
