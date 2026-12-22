"""After successful replay only, check whether IfAbsent can supply any writer pair."""
from collections import Counter
import csv
from hashlib import sha256
from itertools import groupby
import lzma
from pathlib import Path
import sys
import os
import numpy as np
from atlas import state_links
from atlas.sources21 import sources
from whole.choice import HEADER
from whole.body_signal import row_hash

ROOT=Path("whole/results/twentyfirst")


def run():
    assert __debug__ and os.environ["ATLAS_INTAKE"]=="twentyfirst" and len(sys.argv)==3
    folder=Path(sys.argv[1])/"prospective-twentyfirst"
    assert (folder/"replay.commit").read_text().strip()==sys.argv[2] and len(sys.argv[2])==40
    with open("results/twentyfirst-census.csv") as handle:
        pins={r["issue"]:r for r in csv.DictReader(handle)}
    with (ROOT/"receipts.csv").open() as handle:
        receipts={r["issue"]:r for r in csv.DictReader(handle) if r["model"]=="registered"}
    assert pins.keys()==receipts.keys() and len(pins)==178
    old=state_links.ends
    count=Counter()
    def observer(blob,owner):
        reads,writes=old(blob,owner)
        count["readers"]+=int(("access",b"IfAbsent") in reads)
        count["writers"]+=int(("access",b"IfAbsent") in writes)
        return reads,writes
    out=[]
    with lzma.open(ROOT/"methods.tsv.xz","rt") as source:
        reader=csv.reader(source,delimiter="\t")
        assert next(reader)==HEADER
        for key,part in groupby(reader,lambda r:r[0]):
            rows=list(part)
            receipt=receipts.pop(key)
            assert receipt["candidate_order"]==row_hash(rows)
            m=int(receipt["methods"])
            for r in rows:r[0]=""
            with np.load(folder/"reproduced"/(key+".npz"),allow_pickle=False) as data:
                ranks=data["registered"]
            assert sha256(ranks.astype("<i8").tobytes()).hexdigest()==receipt["worst"]
            count.clear()
            state_links.ends=observer
            try:
                _,_,credit,pairs,bad=state_links.support(rows,sources(pins[key]),ranks,m,set())
            finally:
                state_links.ends=old
            assert sha256(credit.astype("<i8").tobytes()).hexdigest()==receipt["support"]
            assert int(pairs.sum())==int(receipt["witnesses"]) and bad==int(receipt["invalid"])
            out.append(dict(issue=key,readers=count["readers"],writers=count["writers"],support=receipt["support"]))
    assert not receipts
    path=ROOT/"property-check.csv"
    if not path.exists():
        with path.open("x") as f:
            writer=csv.DictWriter(f,fieldnames=out[0],lineterminator="\n")
            writer.writeheader()
            writer.writerows(out)
    with path.open() as f:
        assert list(csv.DictReader(f))==[{k:str(v) for k,v in r.items()} for r in out]
    print("verified",len(out),"readers",sum(r["readers"] for r in out),"writers",sum(r["writers"] for r in out),
          "both",sum(bool(r["readers"] and r["writers"]) for r in out))


if __name__=="__main__":
    run()
