"""Receipt for byte-identical replay directories. Public verification needs no graph cache."""
from hashlib import sha256
from pathlib import Path
import sys
from whole.fit_audit import ROOT, indexed, table, save


def block(paths,folder):
    payload="".join(sha256((folder/name).read_bytes()).hexdigest()+"  "+name+"\n" for name in paths)
    return sha256(payload.encode()).hexdigest()


def receipts(work):
    graph=indexed(table(ROOT/"routes/inventory.csv"))
    rows=[]
    for f in (ROOT/"turns67").glob("*-proofs.csv"):
        for r in table(f):
            v=graph[r["issue"]]
            assert r["graph"]==v["graph"]
            rows.append([r["wave"],r["issue"],r["graph"],v["compressed"],v["stream"]])
    assert len(rows)==228
    payload="".join("\t".join(v)+"\n" for v in sorted(rows)).encode()
    if work:
        assert (work/"preflight.tsv").read_bytes()==payload
    yield dict(stage="graphs",entries=len(rows),copies=1,sha256=sha256(payload).hexdigest())
    for module,n,m in [("producers66",31,10),("turns67",24,8)]:
        for extended,expected in [(False,n),(True,m)]:
            p=ROOT/module
            names=sorted(str(f.relative_to(p)) for f in p.glob("counts/*.csv" if extended else "*.csv"))
            passes=("repeat1","repeat2") if extended else ("source","repeat1","repeat2")
            assert len(names)==expected
            h=block(names,p)
            if work:
                assert all(block(names,work/d/module)==h for d in passes)
            yield dict(stage=module+("_counts" if extended else ""),entries=len(names),
                       copies=len(passes),sha256=h)
    for label,folder,n in [("transfer",Path("results"),1),("detail",ROOT/"transfers67",7)]:
        names=["transfers67.csv"] if label=="transfer" else sorted(f.name for f in folder.glob("*.csv"))
        assert len(names)==n
        h=block(names,folder)
        if work:
            for d in ("repeat1","repeat2"):
                assert block(names,work/d/("detail" if label=="detail" else ""))==h
        yield dict(stage=label,entries=n,copies=3,sha256=h)


if __name__=="__main__":
    assert __debug__
    save(Path("results/checkpoints67.csv"),list(receipts(Path(sys.argv[1]) if len(sys.argv)>1 else None)))
