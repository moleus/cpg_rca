"""Where does empirical support disappear? Paired comparisons, grouped by project."""
from collections import Counter, defaultdict

import numpy as np

from fourteenth_tables import sign
from routes_seal import ARMS, LINE, OUT, RESULTS, WAVES, keyed, read, write


def subjects():
    source = keyed(LINE/"channels.csv")
    graph = {r["issue"]:r for w in WAVES for r in read(RESULTS/w/"graphs.csv") if r["view"]=="all"}
    edits = defaultdict(set)
    for r in read(OUT/"edits.csv"):
        if r["model"]=="registered":
            edits[r["issue"]].add(r["id"])
    sets = {(r["issue"],r["arm"]):set(r["ids"].split()) for r in read(OUT/"scores.csv")
            if r["model"]=="registered"}
    matches = defaultdict(list)
    for r in read(OUT/"accepted.csv"):
        if r["kind"] in ("carried","inline"):
            assert r["mode"]=="4"
            matches[r["issue"]].append(r["id"])
    for k,i in keyed(OUT/"inventory.csv").items():
        c,g = source.pop(k),graph[k]
        assert c["wave"]==i["wave"] and i["graph"]==g["digest"]
        assert int(i["p3_read"])==0 and int(i["p4_read"])<=int(g["exactFrameNodes"] or 0)
        assert int(i["p4_roots"])>=int(i["p3_roots"])
        assert int(c["observed"])==int(c["unique"])+int(c["absent"])+int(c["ambiguous"])
        assert int(c["logs"])>0 and edits[k]
        primary = sets[k,"primary"]
        assert primary<=set(matches[k]) and (not matches[k] or int(i["p4_read"]))
        r = dict(issue=k,wave=i["wave"],repo=c["repo"],overlap=c["overlap"],
                **{f:int(c[f]) for f in ("logs","frames","observed","unique","matchedLines")},
                log_nodes=int(i["p3_roots"]),exact_nodes=int(g["exactFrameNodes"] or 0),
                read_nodes=int(i["p4_read"]),chains=len(matches[k]),promoted=len(primary),
                edited=len(primary&edits[k]))
        for a in ("predicate","argument","forwarded"):
            p,q = (sets[k,a+"_"+mode] for mode in ("p3","p4"))
            assert p|q==sets[k,a+"_both"]
            r.update({a+"_p3":len(p),a+"_p4":len(q),a+"_lost":len(p-q),a+"_new":len(q-p),
                      a+"_edits":len((p|q)&edits[k])})
        yield r
    assert not source


def summary(data):
    fields = list(data[0])[4:]
    for group,rows in (("transfer",[r for r in data if r["wave"]!="seventeenth"]),
                       ("no_archive",[r for r in data if r["wave"]!="seventeenth" and r["overlap"]=="0"]),
                       ("development",[r for r in data if r["wave"]=="seventeenth"])):
        repos = sorted({r["repo"] for r in rows})
        # Same project multiplicities at every stage. Percentile intervals are descriptive.
        n = len(repos)
        boot = np.random.default_rng(41127).multinomial(n,[1/n]*n,20000)
        size = np.array([sum(r["repo"]==p for r in rows) for p in repos])
        by_name = {}
        for f in fields:
            z = np.array([sum(r[f]>0 for r in rows if r["repo"]==p) for p in repos])
            by_name[f] = z
            lo,hi = np.quantile((boot@z)/(boot@size),[.025,.975])
            yield dict(group=group,projects=n,n=len(rows),endpoint=f,units=sum(r[f] for r in rows),
                 reports=int(z.sum()),rate=round(z.sum()/len(rows),6),low=round(lo,6),high=round(hi,6),
                 lost="",gained="",p_project="")
        for x,y in (("observed","exact_nodes"),("matchedLines","exact_nodes"),("exact_nodes","read_nodes"),
                    ("read_nodes","chains"),("chains","promoted"),("promoted","edited"),
                    ("predicate_p3","predicate_p4"),("argument_p3","argument_p4")):
            z = by_name[y]-by_name[x]
            lo,hi = np.quantile((boot@z)/(boot@size),[.025,.975])
            yield dict(group=group,projects=n,n=len(rows),endpoint=x+"_to_"+y,units="",
                 reports=int(z.sum()),rate=round(z.sum()/len(rows),6),low=round(lo,6),high=round(hi,6),
                 lost=sum(r[x]>0 and not r[y] for r in rows),gained=sum(r[y]>0 and not r[x] for r in rows),
                 p_project=sign(dict(zip(repos,z.tolist()))))


if __name__=="__main__":
    assert __debug__
    data = list(subjects())
    assert len(data)==238
    stats = list(summary(data))
    write(OUT/"evidence.csv",data)
    write(OUT/"retention.csv",stats)
