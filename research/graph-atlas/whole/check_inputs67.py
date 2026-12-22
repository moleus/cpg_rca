"""Verify the frozen public receipts, two method exports and historical graph order/roles."""
import hashlib
import io
import os
from pathlib import Path
import sys

from whole import anchors60
from whole.fit_audit import ROOT, table, indexed
from whole.routes_extract import OUT as routes, load, keyed, sha


def fhash(path):
    with Path(path).open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()


def check_files():
    files={p:h for h,p in (s.split(maxsplit=1) for s in Path("SHA256SUMS").read_text().splitlines())}
    wanted=set(map(str,anchors60.OUT.glob("*.csv")))
    wanted.update(["whole/results/pm-transfer/ranks.xz","whole/results/pm-transfer/inventory.csv",
                   "whole/results/routes/inventory.csv","whole/results/distant-fit/receipts.csv",
                   "whole/results/distance-transfer/edits.csv","results/directions67.csv",
                   "atlas/transfers67.pl","whole/producers66.py","whole/turns67.py","whole/anchors60.py"])
    for w in anchors60.WAVES:
        folder=ROOT/w
        names=("orders.xz","export.sha256","body.csv") if w in anchors60.CURRENT else ("graphs.csv","methods.tsv.xz")
        wanted.update(str(folder/file) for file in names)
    for name in sorted(wanted):
        assert fhash(name)==files[name],name
    for w,m in zip(anchors60.CURRENT,("M20","M21"),strict=True):
        h,=[r.split()[0] for r in (ROOT/w/"export.sha256").read_text().splitlines()
            if r.endswith("/methods.tsv.xz")]
        assert fhash(os.environ[m])==h
    print("Public inputs",len(wanted),"private exports 2",flush=True)


def check_graphs(out):
    ref=keyed(routes/"inventory.csv")
    pm=keyed(ROOT/"pm-transfer/inventory.csv")
    checked=[]
    for wave in anchors60.WAVES[:-2]:
        expected=indexed(table(anchors60.OUT/(wave+"-proofs.csv")))
        for g,raw in load(Path(os.environ["LAB"]),None,wave,set(expected)):
            k=g["issue"]
            r=ref[k]
            assert g["view"]=="all" and g["sha256"]==r["compressed"] and sha(raw)==r["stream"]
            assert g["digest"]==r["graph"] and raw.endswith(b"D\t"+r["graph"].encode()+b"\n")
            # Pool order includes prior candidates absent from the source declarations.
            assert g["methods"]==r["methods"]==pm[k]["methods"] and expected.pop(k)["order"]==pm[k]["order"]
            order=hashlib.sha256()
            roles=hashlib.sha256()
            n=0
            for line in io.BytesIO(raw):
                if not line.startswith(b"R\t"):
                    continue
                v=line.split(b"\t")
                n+=1
                assert len(v)==26 and int(v[1])==n and int(v[9]) in range(4)
                order.update(v[1]+b"\t"+v[2]+b"\n")
                roles.update(v[1]+b"\t"+v[9]+b"\n")
            assert n==int(g["methods"]) and order.hexdigest()==r["order"] and roles.hexdigest()==r["roles"]
            checked.append([wave,k,g["digest"],g["sha256"],r["stream"]])
            del raw
        assert not expected
        print(wave,len(checked),flush=True)
    assert len(checked)==228
    out.write_text("".join("\t".join(v)+"\n" for v in sorted(checked)))


if __name__=="__main__":
    assert __debug__
    check_files()
    check_graphs(Path(sys.argv[1]))
