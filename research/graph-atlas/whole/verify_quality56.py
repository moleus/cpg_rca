"""Trace top-ten flips in the promotion experiment to roots and paths, by incident."""
from collections import Counter
import sys
from pathlib import Path
from whole.fit_audit import ROOT, table, indexed, save
from whole.quality_prefix56 import BASES, VIEWS, WAVES, DEST


def main(folder):
    ctx = {}
    graphs = {}
    for w in WAVES:
        readings = indexed(table(ROOT / w / "context/cases.csv"))
        assert not readings.keys() & ctx.keys()
        ctx.update(readings)
        graphs.update(indexed([r for r in table(ROOT/w/"graphs.csv") if r["view"]=="all"]))
    proof = table(folder/"ordered.csv")
    assert len(proof)==434
    for name in BASES:
        frame = indexed([r for r in proof if r["base"]==name])
        assert frame.keys()==ctx.keys()==graphs.keys() and len(frame)==217
        assert sum(int(r["pool"]) for r in frame.values())==2391000
        assert all(r["methods"]==graphs[k]["methods"] for k,r in frame.items())
    rows, flips = [], []
    summary = table(folder/"summary.csv")
    for name in BASES:
        cases = indexed([r for r in table(folder/"cases.csv") if r["ranking"]==name])
        assert cases.keys()==ctx.keys()
        check = {r["right"]:r for r in summary if r["group"]=="all" and
                 r["ranking"]==name and r["left"]=="both"}
        for ch in VIEWS[2:]:
            if ch=="both":
                continue
            flags = Counter()
            ids = {"gain":set(),"loss":set()}
            for k,c in ctx.items():
                r = cases[k]
                assert r["repo"]==c["repo"]
                def get(v):
                    return tuple(int(c[v+"_"+s]) for s in ("seeds","reachable","labels"))
                a,b = get("both"),get(ch)
                if ch!="bracket_stack":
                    assert all(before>=after for before,after in zip(a,b))
                if not b[0]:
                    assert r[ch]==r["base"]
                path_lost = a[2]>0 and not b[2]
                flags["lost_path"] += path_lost
                flags["lost_path_no_roots"] += path_lost and not b[0]
                hit = lambda v: 0<int(r[v])<=10
                if hit("both")==hit(ch):
                    continue
                move = "gain" if hit(ch) else "loss"
                ids[move].add(k)
                cause = "no_roots" if not b[0] else "lost_path" if path_lost else "other"
                flags[move+"_"+cause]+=1
                flips.append(dict(ranking=name,view=ch,issue=k,repo=c["repo"],move=move,
                                  condition=cause,lines=c["lines"],base=r["base"],
                                  original=r["both"],masked=r[ch],roots=a[0],remaining_roots=b[0],
                                  pool=a[1],remaining_pool=b[1],reached=a[2],remaining_edits=b[2]))
            for move in ids:
                assert ids[move]==set(check[ch]["gains" if move=="gain" else "losses"].split())
            columns = ("lost_path","lost_path_no_roots",*(m+"_"+s for m in ids for s in ("no_roots","lost_path","other")))
            rows.append(dict(ranking=name,view=ch,**{k:flags[k] for k in columns}))
    save(folder/"transitions.csv",rows)
    save(folder/"flips.csv",flips)
    print("verified",len(rows),"comparisons and",len(flips),"paired changes, including repeated issues")


if __name__=="__main__":
    assert __debug__ and len(sys.argv)<=2
    main(Path(sys.argv[1]) if len(sys.argv)>1 else DEST/"quality")
