"""Audit already computed anchors60 orders. Never project an edit judgment back to the scorer."""
from collections import defaultdict
from pathlib import Path
import sys

from whole.anchors60 import OUT, WAVES, ARMS
from whole.fit_audit import table, indexed, save, sign


def hit(position):
    return 0 < int(position) <= 10


def audit(waves):
    reports, edits = {}, defaultdict(list)
    for w in waves:
        src = indexed(table(OUT / (w+"-reports.csv")))
        assert src.keys()==indexed(table(OUT / (w+"-proofs.csv"))).keys()
        assert not src.keys() & reports.keys()
        reports.update(src)
        for e in table(OUT / (w+"-edits.csv")):
            assert e["issue"] in src and e["wave"]==w
            edits[e["issue"]].append(e)
    for k,c in reports.items():
        labels = edits[k]
        assert len(labels)==len({e["id"] for e in labels})==int(c["labels"])
        assert int(c["bridgeN"])==int(c["shiftN"])
        for arm in ARMS:
            assert int(c[arm])==min((int(e[arm]) for e in labels),default=0)
            if arm!="distant" and int(c[arm+"N"])==0:
                assert all(e[arm]==e["distant"] for e in labels)
        for e in labels:
            assert int(e["selected"]) in (0,1)
            if int(e["selected"]):
                assert int(e["data"])<0 and max(int(e["line"]),int(e["method"]))>0
                assert int(e["bridge"])<=int(e["distant"])
            else:
                assert int(e["bridge"])>=int(e["distant"])
    return reports,edits


def detail(cases, edits, panel, group):
    keys = [k for k,c in cases.items() if group=="all" or
            (c["difficult"]=="1" and (group=="hard" or c["separate"]=="1"))]
    base = {k for k in keys if hit(cases[k]["distant"])}
    ordinary, line, broad, chosen, changed = (set() for _ in range(5))
    ids = []
    for k in keys:
        for e in edits[k]:
            if int(e["data"])>0:
                ordinary.add(k)
            if int(e["line"])>0:
                line.add(k)
            if int(e["method"])>0:
                broad.add(k)
            if int(e["selected"]):
                chosen.add(k)
                ids.append((k,e["id"]))
            if e["bridge"]!=e["distant"]:
                changed.add(k)
    need = (4*len(keys)+4)//5
    reachable = ordinary | line | broad
    print(panel,group,len(keys),len(base),len(ordinary),len(line),len(broad),len(reachable),
          len(chosen),len(ids),len(base|chosen),len(base|reachable))
    return dict(panel=panel,group=group,n=len(keys),need=need,base=len(base),
                ordinary=len(ordinary),exact=len(line),broad=len(broad),either=len(line|broad),
                newly_exact=len(line-ordinary),newly_broad=len(broad-ordinary),
                newly_either=len((line|broad)-ordinary),union=len(reachable),
                new_edits=sum(int(e["data"])<0 and max(int(e["line"]),int(e["method"]))>0
                              for k in keys for e in edits[k]),
                selected_edits=len(ids),selected_cases=len(chosen),selected_first=len(chosen-ordinary),
                selected_misses=len(chosen-base),bridge_ceiling=len(base|chosen),
                all_paths_ceiling=len(base|reachable),bridge_changed_best=len(changed),
                first_reached=" ".join(sorted((line|broad)-ordinary)),
                selected=" ".join(k+"/"+i for k,i in sorted(ids)),
                missed_selected=" ".join(sorted(chosen-base)))


def main(dest):
    summaries = table(OUT/"summary.csv")
    effects, coverage = [], []
    for panel,waves,n in (("historical",WAVES[:-2],228),("recent",WAVES[-2:],217)):
        cases, edits = audit(waves)
        assert len(cases)==n
        for group in ("all","hard","separateHard"):
            cov = detail(cases,edits,panel,group)
            coverage.append(cov)
            rows = [r for r in cases.values() if group=="all" or (int(r["difficult"])
                    and (group=="hard" or int(r["separate"])))]
            for a in ARMS[1:]:
                ref, = (r for r in summaries if (r["panel"],r["group"],r["arm"])==(panel,group,a))
                diffs = defaultdict(int)
                g,l = [],[]
                for r in rows:
                    d=int(hit(r[a]))-int(hit(r["distant"]))
                    diffs[r["repo"]]+=d
                    if d:
                        (g if d>0 else l).append(r["issue"])
                assert sorted(g)==ref["gains"].split() and sorted(l)==ref["losses"].split()
                assert int(ref["hits"])==cov["base"]+sum(diffs.values())
                effects.append(dict(**ref,projects=len(diffs),improved=sum(v>0 for v in diffs.values()),
                                    declined=sum(v<0 for v in diffs.values()),project_p=sign(diffs)))
    save(dest/"paths.csv",coverage)
    save(dest/"paired.csv",effects)


if __name__=="__main__":
    assert __debug__
    main(Path(sys.argv[1]) if len(sys.argv)>1 else OUT)
