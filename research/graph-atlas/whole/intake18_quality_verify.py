"""Reconcile paired effects by direct enumeration and independently checked resampling."""
import hashlib
import json
import sys
from collections import Counter
from functools import lru_cache
from itertools import product
from pathlib import Path

import numpy as np

from fifteenth_verify import BASE, keyed, write

ROOT = BASE/"eighteenth"
DIR = ROOT/"excerpt"
CUTS = ("first","short","no_stack","no_log")
ENDPOINTS = ("any_root","values_targets","receiver_targets","bothcall_targets","call_zero","call_inclusive","hit")


@lru_cache(maxsize=None)
def draws(n):
    samples = np.random.default_rng(20261221).integers(n,size=(20000,n))
    return np.column_stack([(samples==i).sum(axis=1) for i in range(n)])


def check_effect(changes,sizes,ref):
    projects = sorted(sizes)
    vector = np.array([changes[k] for k in projects])
    levels = np.array([sizes[k] for k in projects])
    actual = abs(int(vector.sum()))
    signs = np.array(list(product([-1,1],repeat=len(projects))))
    p = float(np.mean(np.abs(signs@vector)>=actual))
    n = len(projects)
    boots = 100*(draws(n)@vector)/(draws(n)@levels)
    lo,hi = np.round(np.quantile(boots,[.025,.975]),3)
    assert p==float(ref["p_project"])
    assert [lo,hi]==[float(ref[c]) for c in ("lo_pp","hi_pp")]
    assert float(ref["delta_pp"])==round(100*sum(changes.values())/sum(sizes.values()),3)


def verify(scratch=None):
    obs = keyed(ROOT/"observations.csv")
    raw = keyed(DIR/"cases.csv","issue","view")
    pairs = keyed(DIR/"paired.csv","group","view","endpoint")
    streams = keyed(ROOT/"streams.csv","issue","view")
    graph = keyed(ROOT/"graphs.csv","issue","view")
    audit = keyed(ROOT/"all-audit.csv")
    assert len(raw)==175 and len(pairs)==280 and len(obs)==35 and obs.keys()==audit.keys()
    seen = set()
    for (k,v),r in raw.items():
        ref = obs[k]
        projection = r["projection"]
        other = raw[k,projection]
        for c in set(r)-{"view","projection"}:
            assert r[c]==other[c]
        assert other["projection"]==projection
        if v=="all":
            assert streams[k,"all"]["sha256"]==r["stream"]
            for field in ("anchors","stack","values_targets","receiver_targets","bothcall_targets","supplied"):
                assert r[field]==audit[k][field]
        elif projection==v:
            seen.add((k,v))
            if scratch:
                stem = scratch/v/(k+".all")
                meta = json.loads(Path(str(stem)+".json").read_bytes())
                g = graph[k,"all"]
                assert meta["sha256"]==r["stream"]
                assert hashlib.sha256(Path(str(stem)+".tsv.gz").read_bytes()).hexdigest()==r["stream"]
                for field in ("manifest","parent","digest","methods","edges","nodes","parsed","diagnostics",
                              "syntax","unvisitedSites","boundMethods","unboundAccess","boundAccess",
                              "sourceInvocations","siteSource","siteOther","siteUncertain","varSyntax"):
                    assert str(meta.get(field,0))==str(g.get(field) or 0),(k,v,field)
        a,b = {"all":("anchors","stack"),"first":("first","frames1"),"short":("limit128","frames5"),
               "no_stack":("anchors",None),"no_log":(None,"stack")}[v]
        x,y = int(ref[a]) if a else 0,int(ref[b]) if b else 0
        assert (x,y)==(int(r["anchors"]),int(r["stack"]))
        assert int(r["any_root"])==int(x+y>0)
        assert int(r["hit"])==int(0<int(r["supplied"])<=10)
        assert int(r["call_inclusive"])==int(r["call_zero"])+int(r["bothcall_targets"])
        assert int(r["call_inclusive"])<=int(audit[k]["mapped"])
    assert len(seen)==51
    repos = sorted({r["repo"] for r in obs.values()})
    assert len(repos)==9
    for omit in (None,*repos):
        group = "intake" if not omit else "without_"+omit
        keys = [k for k in obs if obs[k]["repo"]!=omit]
        sizes = Counter(obs[k]["repo"] for k in keys)
        for v in CUTS:
            for endpoint in ENDPOINTS:
                r = pairs.pop((group,v,endpoint))
                before = {k for k in keys if int(raw[k,"all"][endpoint])}
                after = {k for k in keys if int(raw[k,v][endpoint])}
                lost,gained = before-after,after-before
                assert len(before)==int(r["before"]) and len(after)==int(r["after"])
                assert len(lost)==int(r["loss"]) and len(gained)==int(r["gain"])
                assert len(keys)==int(r["n"]) and len(sizes)==int(r["repos"])
                changes = Counter(obs[k]["repo"] for k in gained)
                changes.subtract(obs[k]["repo"] for k in lost)
                check_effect(changes,sizes,r)
                if omit:
                    continue
                missing = sum(not int(raw[k,v]["any_root"]) for k in lost)
                yield dict(view=v,endpoint=endpoint,lost=len(lost),no_root=missing,still_root=len(lost)-missing,
                           gained=len(gained),projects_losing=len({obs[k]["repo"] for k in lost}),
                           net_negative=sum(x<0 for x in changes.values()),
                           net_positive=sum(x>0 for x in changes.values()))
    assert not pairs


if __name__=="__main__":
    assert __debug__
    write(DIR/"mechanism.csv",list(verify(Path(sys.argv[1]) if len(sys.argv)>1 else None)))
    print("175 projections, 51 distinct additional graph inputs and 280 paired estimates checked")
