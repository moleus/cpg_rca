"""Vary only path promotion with observed inputs. Freeze both full-information bases."""
from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path
import lzma
import sys
import numpy as np

from whole.audit_reach52 import WAVES, paired_p
from whole.context_check21 import NAMES
from whole.fit_audit import ROOT, indexed, table, save, sign
from whole.prefix56 import DEST, digest, order, stream

BASES = ("registered", "distant")
VIEWS = ("base", "unlimited", *NAMES)
CELLS = ("base", "unlimited", *(v + suffix for v in NAMES for suffix in ("", "_rotate")))


def channels(wave, graphs):
    path = ROOT / wave / "context"
    counts, checks = (indexed(table(path / (f+".csv"))) for f in ("cases","checks"))
    assert counts.keys() == checks.keys() == graphs.keys()
    result = {}
    with lzma.open(path / "depths.xz", "rb") as f:
        for k in (checks if wave=="twentieth" else counts):
            info = checks[k]
            c = counts[k]
            m = int(info["methods"])
            assert int(graphs[k]["methods"])==m and info["original"]==graphs[k]["sha256"]
            assert len(NAMES)==int(info["variants"])
            raw = f.read(4+(4+m)*len(NAMES))
            assert sha256(raw).hexdigest()==info["depths"] and int.from_bytes(raw[:4],"big")==m
            masks = {}
            for j,name in enumerate(NAMES):
                p = 4+(4+m)*j
                v = np.frombuffer(raw,"i1",count=m,offset=p+4)
                assert np.all((v==-1)|((v>=1)&(v<=24)))
                assert int(c[name+"_seeds"]) == int.from_bytes(raw[p:p+4],"big")
                assert int(c[name+"_reachable"]) == int((v>0).sum())
                masks[name] = v
            result[k] = masks
        assert not f.read(1)
    return result, counts


def orders(base, reach):
    n = len(base)
    mask = np.pad(reach, (0,n-len(reach)))
    ranked = order(base.astype("<i8"),mask,5).astype("<i4")
    assert np.array_equal(base[base<=5],ranked[base<=5])
    return ranked


def run(wave):
    graphs = indexed([r for r in table(ROOT/wave/"graphs.csv") if r["view"]=="all"])
    vectors, cases = channels(wave,graphs)
    proofs = indexed(table(DEST/(wave+"-proofs.csv")))
    rows, evidence, data = {}, [], {}
    for k,depth,ranks in stream(wave,None):
        c, masks, ref = cases[k], vectors[k], proofs.pop(k)
        assert k not in rows and c["repo"]==graphs[k]["repo"]
        assert np.array_equal(masks["both"], np.where(depth[1]>24,-1,depth[1]))
        data[k] = {}
        for name in BASES:
            base = ranks[name]
            v = dict(base=base,unlimited=orders(base,depth[1]>0))
            assert digest(base)==ref[name] and digest(v["unlimited"])==ref[name+"_data5"]
            for ch in NAMES:
                reach = masks[ch]>0
                v[ch] = orders(base,reach)
                v[ch+"_rotate"] = orders(base,np.roll(reach,len(reach)//2))
            assert tuple(v)==CELLS
            data[k][name] = v
            evidence.append(dict(wave=wave,issue=k,base=name,methods=len(depth[1]),pool=len(base),
                                 all_orders_sha256=sha256(b"".join(v[x].astype("<i4").tobytes() for x in CELLS)).hexdigest()))
        rows[k] = dict(wave=wave,issue=k,repo=c["repo"],multi=int(int(c["lines"])>1),
                       errors=int(int(c["errors"])>0),separate=int(c["audited"]),hard=int(c["panel"]))
    assert not proofs and rows.keys()==vectors.keys()
    targets = defaultdict(dict)
    for t in table(ROOT/wave/"context/edits.csv"):
        key, idx = t["issue"], int(t["id"])-1
        assert idx>=0 and idx not in targets[key]
        targets[key][idx] = t
    opened = indexed(table(DEST/(wave+"-reports.csv")))
    assert rows.keys()==opened.keys() and targets.keys()<=rows.keys()
    assert sum(map(len,targets.values()))=={"twentieth":111,"twentyfirst":549}[wave]
    output = []
    for k,r in rows.items():
        labels = targets[k]
        c = cases[k]
        assert int(c["gold"])==int(opened[k]["labels"])==len(labels)
        assert r["hard"]==int(opened[k]["difficult"])
        for ch,d in vectors[k].items():
            assert all(int(t[ch])==d[i] for i,t in labels.items())
        for name,v in data[k].items():
            best = {a:min((int(x[i]) for i in labels),default=0) for a,x in v.items()}
            assert best["base"]==int(opened[k][name])
            assert best["unlimited"]==int(opened[k][name+"_data5"])
            for ch,d in vectors[k].items():
                # Independent worst-rank count over the complete pool for each edit.
                preferred = (v["base"]<=5).copy()
                preferred[:len(d)] |= d>0
                for i in labels:
                    ahead = v["base"]<=v["base"][i]
                    assert v[ch][i] == (ahead & preferred if preferred[i] else ahead | preferred).sum()
            output.append(dict(**r,ranking=name,labels=len(labels),**best))
    return output,evidence


def estimate(rows, name, group, left, right):
    selected = lambda k: {r["issue"] for r in rows if 0<r[k]<=10}
    a,b = selected(left),selected(right)
    gain,loss = b-a,a-b
    d, families = Counter(), Counter()
    for r in rows:
        k,p = r["issue"],r["repo"]
        delta = int(k in gain)-int(k in loss)
        d[p] += delta
        families[next((x for x in ("maven","commons") if p.startswith(x+"-")),p)] += delta
    assert sum(d.values())==len(b)-len(a)
    return dict(ranking=name,group=group,left=left,right=right,n=len(rows),projects=len(d),
                before=len(a),after=len(b),gained=len(gain),lost=len(loss),net=sum(d.values()),
                paired_p=paired_p(len(gain),len(loss)),project_p=sign(d),family_p=sign(families),
                gains=" ".join(sorted(gain)),losses=" ".join(sorted(loss)))


def main(out):
    rows, hashes, summary = [], [], []
    for wave in WAVES:
        obs, proofs = run(wave)
        rows.extend(obs)
        hashes.extend(proofs)
    assert len(rows)==len(hashes)==434
    for name in BASES:
        all_rows = [r for r in rows if r["ranking"]==name]
        assert len({r["issue"] for r in all_rows})==217
        groups = {"all":all_rows,"non_maven":[r for r in all_rows if not r["repo"].startswith("maven-")]}
        for key in ("hard","multi","separate","errors"):
            groups[key] = [r for r in all_rows if r[key]]
        assert [len(g) for g in groups.values()]==[217,135,8,131,86,123]
        contrasts = [("base",a) for a in VIEWS[1:]]
        contrasts += [("both",a) for a in VIEWS[1:] if a!="both"]
        contrasts += [(a+"_rotate",a) for a in NAMES]
        for group, subset in groups.items():
            summary.extend(estimate(subset,name,group,a,b) for a,b in contrasts)
    out.mkdir(exist_ok=True)
    for f,records in (("ordered",hashes),("cases",rows),("summary",summary)):
        p = out/(f+".csv")
        save(p,records)
        print(sha256(p.read_bytes()).hexdigest(),len(records),f)


if __name__=="__main__":
    assert __debug__ and len(sys.argv)<=2
    main(Path(sys.argv[1]) if len(sys.argv)>1 else DEST/"quality")
