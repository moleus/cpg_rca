"""Offline cross-checks from the score receipts, individual ranks and structural projections."""
import csv
import sys
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parent
LAB = ROOT/"results/line-transfer"
DEV = "seventeenth"


def rows(path):
    with path.open() as f:
        return list(csv.DictReader(f))


def get(name):
    return rows(LAB/(name+".csv"))


def hit(n):
    return 0<int(n or 0)<=10


def verify(perl=None):
    assert __debug__
    src = get("sources")
    assert len({r["issue"] for r in src})==len(src)==238 and not any(r["error"] for r in src)
    typed = {(r["wave"],r["issue"]) for r in rows(ROOT.parent/"results/typed-observations.csv")
             if r["wave"]!="original"}
    assert len(typed)==228 and typed=={(r["wave"],r["issue"]) for r in src if r["wave"]!=DEV}
    assert len(get("receipts"))==3460
    cases,edits = get("cases"),get("edits")
    lookup = {(r["issue"],r["id"],r["model"]):r for r in edits}
    assert len(cases)==496 and len(lookup)==len(edits)==2102
    old = rows(ROOT/"results/seventeenth/sensitivity/edits.csv")
    assert len(old)==24
    for r in old:
        for model in ("initialized","registered"):
            a=lookup[r["issue"],r["id"],model]
            assert a["base"]==r[model] and a["role"]==r["role"]
    if perl:
        count = 0
        for w in set(r["wave"] for r in src):
            for r in rows(perl/(w+".csv")):
                if w!=DEV and (w,r["issue"]) not in typed:
                    continue
                a=lookup[r["issue"],r["id"],"initialized"]
                assert r["prior"]==a["base"] and r["pool"]==a["pool"]
                assert r["line_only"]==a["line_only"] and r["line_two"]==a["line_two"]
                count+=1
        assert count==1051
        print("Perl ranks",3*count)
    grouped=defaultdict(list)
    for r in edits:
        grouped[r["issue"],r["model"],"all"].append(r)
        if r["role"]=="behavior":
            grouped[r["issue"],r["model"],"behavior"].append(r)
    arms = list(cases[0])[list(cases[0]).index("base"):]
    for c in cases:
        selected=grouped[c["issue"],c["model"],c["view"]]
        assert len(selected)==int(c["keys"])
        for arm in arms:
            expected = min((int(r[arm]) for r in selected if r[arm]),default="" if selected else 0)
            if not selected and arm.startswith("moved"):
                expected=""
            assert str(expected)==c[arm],(arm,c)
    sections = defaultdict(list)
    for unit,items in [("cases",cases),("edits",edits)]:
        for r in items:
            if r["wave"]==DEV:
                if r.get("view","all")=="all":
                    sections["development",unit,r["model"]].append(r)
                if r.get("view",r.get("role"))=="behavior":
                    sections["behavior",unit,r["model"]].append(r)
            else:
                for group in ("transfer",r["wave"],"overlap" if int(r["overlap"]) else "no_archive"):
                    sections[group,unit,r["model"]].append(r)
                if int(r["shifts"] or 0):
                    sections["shifted",unit,r["model"]].append(r)
    trends = Counter()
    summary=get("summary")
    for s in summary:
        g,u,m,t=(s[k] for k in ("group","unit","model","arm"))
        data=sections[g,u,m]
        assert len(data)==int(s["n"])
        diff=Counter(int(hit(r[t]))-int(hit(r["base"])) for r in data)
        assert (diff[1],diff[-1])==(int(s["wins"]),int(s["losses"]))
        assert sum(hit(r[t]) for r in data)==int(s["top10"])
        assert sum(not r[t] for r in data)==int(s["failed"])
        assert sum(r[t]=="1" for r in data)==int(s["top1"])
        assert abs(mean(1/int(r[t]) if 0<int(r[t] or 0)<=30 else 0 for r in data)-float(s["mrr30"]))<5.1e-8
        if g in ("transfer","development","behavior","ninth") and (g=="ninth")==t.startswith("moved"):
            for r in data:
                if hit(r[t])!=hit(r["base"]):
                    trends[g,u,m,t,r["issue"],r.get("id",""),r["base"],r[t] or "0"]+=1
    assert trends==Counter(tuple(r[k] for k in ("group","unit","model","arm","issue","id","before","after"))
                           for r in get("transitions"))
    chains=defaultdict(list)
    for r in get("hops"):
        chains[r["issue"],r["id"]].append(r)
    for r in get("witnesses"):
        chain=chains.pop((r["issue"],r["id"]),[])
        assert len(chain)==int(r["raw_exact"])+1
        for i,node in enumerate(chain):
            assert i==int(node["step"]) and node["to"]==(chain[i-1]["node"] if i else "0")
        assert not chain or chain[-1]["owner"]==r["id"]
    assert not chains
    rows_by_group=defaultdict(lambda:defaultdict(list))
    for r in get("positions"):
        rows_by_group[r["view"],r["model"],r["arm"],r["change"]][r["issue"]].append(r)
    for s in get("position-summary"):
        choices=rows_by_group.pop((s["view"],s["model"],s["arm"],s["change"]))
        assert len(choices)==10 and sum(map(len,choices.values()))==int(s["runs"])
        for col in ("before","after","reached"):
            v=sum(mean(int(x[col]) if col=="reached" else int(hit(x[col])) for x in part) for part in choices.values())
            assert abs(float(s[col])-v)<1e-8
    assert not rows_by_group
    print(len(src),"reports",len(edits)//2,"edit keys",len(summary),"summaries",sum(trends.values()),"transitions")


if __name__=="__main__":
    verify(Path(sys.argv[1]) if len(sys.argv)>1 else None)
