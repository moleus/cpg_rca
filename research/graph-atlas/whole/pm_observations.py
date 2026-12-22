"""Reconcile the published quality tables. Does not read raw messages or refit models."""
from collections import Counter
from fourteenth_tables import sign
from pm_public import HERE, read, by
from seventeenth_joint import load, contrasts


def service():
    d=HERE/"service-quality"
    runs=read(d/"stack-counts.csv")
    variants=read(d/"stack-variants.csv")
    ranks=by(read(d/"stack-ranks.csv"),"case","mode")
    assert len(runs)==30 and len(ranks)==210 and len(variants)==21
    assert len(set(r["target"] for r in runs))==4
    assert set(Counter(r["scenario"] for r in runs).values())=={3}
    for side,values in (("before",(439914,11,88,0,11,0)),("after",(434714,2695,24675,2687,20,18))):
        totals=[sum(int(r[side+x]) for r in runs) for x in ("","_marked","_frame_matches","_target_marked")]
        totals+=[sum(int(r[side+x])>0 for r in runs) for x in ("_marked","_target_marked")]
        assert tuple(totals)==values
    for v in variants:
        changes=Counter()
        blocks=Counter()
        rr=hits=0
        for r in runs:
            k=r["case"]
            ref=ranks[k,"full"]
            row=ranks[k,v["mode"]]
            assert row["scenario"]==r["scenario"]
            a,b=int(ref[v["channel"]]),int(row[v["channel"]])
            delta=(b==1)-(a==1)
            changes[delta]+=1
            hits+=int(b==1)
            rr+=1/b if b else 0
            blocks[r["scenario"]]+=delta
            if row["mode"]=="marker":
                assert row["same_scores"]=="1" and a==b
        assert hits==int(v["hits"]) and round(rr/30,6)==float(v["mrr"])
        assert changes[1]==int(v["gain"]) and changes[-1]==int(v["loss"]) and sign(blocks)==float(v["p_two"])
    pool=[r for r in read(HERE/"fourteenth/archive-services.csv") if r["variant"]=="scoped"]
    assert Counter(int(r["positive_candidates"]) for r in pool)=={9:29,8:1}
    for r in pool:
        n=int(r["positive_candidates"])
        assert abs(float(r["random_top1"])-1/n)<1e-10
        assert abs(float(r["random_mrr"])-sum(1/j for j in range(1,n+1))/n)<1e-10
        assert r["rank"]==ranks[r["case"],"full"]["scope"]
    original=by([r for r in read(d/"rpc-variants.csv") if r["dataset"]=="RE3-OB" and r["mode"]=="actual"],"method")
    assert original["proto",]["differing_from_scope"]=="0"
    assert all(original[x,]["hits"]=="25" and float(original[x,]["mrr"])==.9 for x in ("proto","scope"))
    blocks=Counter()
    for r in runs:
        v=ranks[r["case"],"full"]
        blocks[r["scenario"]]+=int(v["scope"]=="1")-int(v["logs"]=="1")
    assert sum(blocks.values())==7 and sum(bool(x) for x in blocks.values())==3 and sign(blocks)==.25
    assert sum(int(r["after_marked"]) for r in runs if r["scenario"]=="re3ob_adservice_f4")==2131
    visibility=[r for r in read(d/"visibility.csv") if r["min_spans_per_side"]=="1"]
    assert sum(int(r["target"]) for r in visibility)==225
    assert sum(int(r["target_silent"]) for r in visibility)==28
    alignment=read(d/"alignment.csv")[0]
    assert (alignment["flagged_silent"],alignment["tail"],alignment["assignments"])==("26","1","25")
    print("30 runs, 10 scenarios, 21 variant rows and candidate counts verified")


def observations():
    rows=load()
    reference=read(HERE/"seventeenth/joint.csv")
    assert [{k:str(v) for k,v in r.items()} for r in contrasts(rows)]==reference
    frame=read(HERE/"pm-frames/graphs.csv")
    assert len(frame)==234
    for after,expected in ((False,(130,118,169)),(True,(136,118,175))):
        stack={r["issue"] for r in frame if int(r["stack"]) or (after and int(r["added"]))}
        log={r["issue"] for r in frame if int(r["logger"])}
        assert (len(stack),len(log),len(stack|log))==expected
    print("665 observations in 44 projects and 234 stack unions verified")


if __name__=="__main__":
    assert __debug__
    service()
    observations()
