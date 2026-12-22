"""Private projection. Publish only local integer keys, distances, counters and edge kinds."""
import csv
import lzma
from pathlib import Path
import sys
from whole.fit_audit import ROOT,table,save

def main(folder):
    t=ROOT/"twentyfirst"
    src=folder/"variable-census"
    edits={(r["issue"],r["id"]) for r in table(t/"evaluation/edits.csv")}
    names={}
    with lzma.open(t/"methods.tsv.xz","rt") as f:
        for r in csv.reader(f,delimiter="\t"):
            if tuple(r[:2]) in edits:
                names[r[0],r[2]]=r[1]
    assert len(names)==len(edits)==549
    dst=t/"variable-census"
    dst.mkdir(exist_ok=True)
    save(dst/"cases.csv",table(src/"cases.csv"))
    for name in ("paths","loops"):
        rows=[]
        for r in table(src/(name+".csv")):
            r.pop("points",None)
            r["id"]=names[r["issue"],r.pop("method")]
            assert all(s.isalpha() for s in r.get("transfers","").split())
            rows.append(r)
        assert len(rows)==len(edits)*(4 if name=="paths" else 2)
        save(dst/(name+".csv"),rows)

if __name__=="__main__":
    assert __debug__
    main(Path(sys.argv[1]))
