"""One fixed collection-origin tier over initialization with abstention above nine."""
import json
import sys
from pathlib import Path

import numpy as np

from routes_seal import RESULTS, batches, panel, promote, read, record, sha, write

DEST = RESULTS/"collection-origins"
VARIANTS = ("base","same","name","different")


def tiers(events):
    for arm in VARIANTS:
        ids = {e["writer"] for e in events if arm=="name" or e["kind"]==arm}
        state = "baseline" if arm=="base" else "empty" if not ids else "overflow" if len(ids)>9 else "active"
        yield arm,ids,state


def score(rows,events):
    pos = {int(r[1]):i for i,r in enumerate(rows) if not r[1].startswith("u")}
    base = np.array([float(r[4] or 0.) for r in rows])
    for arm,writers,state in tiers(events):
        selected = writers if state=="active" else set()
        mask = np.zeros(len(rows),bool)
        for writer in selected:
            i = pos[writer]
            assert rows[i][3]=="1" and rows[i][15]=="0"
            mask[i]=True
        assert int(mask.sum())==len(selected)
        yield dict(**record("initialized",arm,promote(base,mask),len(selected)),
                   status=state,writers=len(writers),ids=" ".join(map(str,sorted(selected))))


def seal(folder):
    checks,events,scores = [],[],[]
    for w in ("seventeenth","eighteenth"):
        receipts = {r["issue"]:r for r in read(RESULTS/w/"predictions.csv") if r["model"]=="initialized"}
        assert len(receipts)==(10 if w=="seventeenth" else 4)
        if w=="seventeenth":
            assert receipts.keys()=={k for k,p in panel().items() if p["wave"]==w}
        for k,rows in batches(w,receipts):
            old = receipts.pop(k)
            info,marks = json.loads((folder/(k+".json")).read_bytes())
            assert info["wave"]==w and info["issue"]==k and info["output"]==sha((folder/(k+".txt")).read_bytes())
            order = sha("".join("\t".join(r[:3])+"\n" for r in rows).encode())
            assert order==old["candidate_order"] and len(rows)==int(old["pool"])
            assert info["order"]==sha("".join(r[1]+"\t"+r[2]+"\n" for r in rows if r[1].isdigit()).encode())
            assert info["roots"]==sum(int(r[15])>0 for r in rows)
            checks.append(dict(**info,pool=len(rows),candidate_order=order))
            events.extend(dict(wave=w,issue=k,ordinal=i,**e) for i,e in enumerate(marks,1))
            for receipt in score(rows,marks):
                if receipt["arm"]=="base":
                    for c in ("scores","ahead","tied"):
                        assert str(receipt[c])==old[c]
                scores.append(dict(wave=w,issue=k,**receipt))
        assert not receipts
    assert len(scores)==56
    for name,data in (("readers",checks),("witnesses",events),("scores",scores)):
        p=DEST/(name+".csv")
        if not p.exists():
            write(p,data)
        assert read(p)==[{k:str(v) for k,v in row.items()} for row in data]
        print(name,len(data))


if __name__=="__main__":
    assert __debug__ and len(sys.argv)==2
    seal(Path(sys.argv[1]))
