"""Count a size-matched random priority tier conditional on saved rankings."""
import hashlib
import os
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

from whole.line_placebo import count,ways
from .line_assess import (DEV, MODELS, OUT, WAVES, candidates, check_seal, choice,
                          hit, index, row_hash, rules, save)


def compare():
    cases={(r["issue"],r["model"]):r for r in choice.read(OUT/"cases.csv") if r["wave"]!=DEV}
    targets=defaultdict(set)
    for r in choice.read(OUT/"edits.csv"):
        if r["wave"]!=DEV and r["model"]=="initialized":
            targets[r["issue"]].add(r["id"])
    receipts={(r["issue"],r["model"],r["arm"]):r for r in choice.read(OUT/"receipts.csv")}
    audit=index(OUT/"audit.csv")
    method,deep=[choice.HEADER.index("all_"+c) for c in ("raw_methods","deep_receiver")]
    for w in WAVES[:-1]:
        keys={r["issue"] for r in cases.values() if r["wave"]==w}
        for key,rows in candidates(w,keys):
            assert row_hash(rows)==audit[key]["order"]
            pool={i for i,r in enumerate(rows) if r[3]=="1"}
            two=rules.tiers(rows,[])["line_two"]
            selected=set(map(int,np.flatnonzero(two)))
            n,k=len(rows),len(selected)
            assert selected<=pool
            ma={i for i in selected if int(rows[i][method])<0}
            da={i for i in selected if int(rows[i][deep])<0}
            ids=targets.pop(key)
            gold={i for i,r in enumerate(rows) if r[1] in ids}
            assert len(gold)==len(ids)
            shuffle=1-ways(n-len(gold),10)/ways(n,10)
            with np.load(Path(os.environ["OUTPUT"])/w/(key+".npz")) as f:
                for m in MODELS:
                    scores=f[m]
                    ref=cases.pop((key,m))
                    for arm,vec in [("base",scores),("line_two",rules.promote(scores,two))]:
                        r=receipts[key,m,arm]
                        assert hashlib.sha256(vec.astype("<f8").tobytes()).hexdigest()==r["scores"]
                        assert rules.rank(vec,list(gold))==int(ref[arm])
                    assert k==int(r["promoted"])
                    wins,total=count(scores.tolist(),pool,gold,k)
                    if not k:
                        assert wins==hit(ref["base"])
                    yield dict(wave=w,issue=key,repo=ref["repo"],overlap=ref["overlap"],model=m,
                               candidates=n,production=len(pool),targets=len(gold),two=k,
                               without_methods=len(ma),without_deep=len(da),isolated=len(ma&da),
                               selected_targets=len(selected&gold),before=int(ref["base"]),after=int(ref["line_two"]),
                               tier_probability=wins/total,shuffle_probability=shuffle)
        print(w,len(keys),flush=True)
    assert not cases and not targets


def summary(data):
    for m in MODELS:
        for name,subset in [("transfer",lambda r:True),("no_archive",lambda r:r["overlap"]=="0"),
                            ("empty",lambda r:r["two"]==0),("small",lambda r:0<r["two"]<10),
                            ("large",lambda r:r["two"]>=10)]:
            group=[r for r in data if r["model"]==m and subset(r)]
            dist=np.array([1.])
            for r in group:
                p=r["tier_probability"]
                dist=np.convolve(dist,[1-p,p])
            assert abs(float(dist.sum())-1)<1e-10
            observed=sum(hit(r["after"]) for r in group)
            yield dict(group=name,model=m,n=len(group),
                       **{c:sum(r[c] for r in group) for c in ["two","without_methods","without_deep",
                                                              "isolated","selected_targets"]},
                       with_target=sum(bool(r["selected_targets"]) for r in group),
                       before=sum(hit(r["before"]) for r in group),after=observed,
                       wins=sum(not hit(r["before"]) and hit(r["after"]) for r in group),
                       losses=sum(hit(r["before"]) and not hit(r["after"]) for r in group),
                       random_tier=sum(r["tier_probability"] for r in group),
                       random_wins=sum(r["tier_probability"] for r in group if not hit(r["before"])),
                       random_losses=sum(1-r["tier_probability"] for r in group if hit(r["before"])),
                       p_at_least=min(1.,float(dist[observed:].sum()/dist.sum())),
                       shuffle=sum(r["shuffle_probability"] for r in group))


if __name__=="__main__":
    check_seal(sys.argv[1])
    items=list(compare())
    assert len(items)==456
    save("random",items)
    save("random-summary",list(summary(items)))
