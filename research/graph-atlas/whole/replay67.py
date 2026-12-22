"""Observe completed predictions without changing the registered replay or reading new labels."""
from collections import defaultdict
from pathlib import Path
import sys
import numpy as np

from whole import producers66, turns67
from whole.choice import worst
from whole.fit_audit import indexed, save, table
from whole.prefix56 import digest


def replay(module, wave, dest, source):
    dest.mkdir(exist_ok=True, parents=True)
    module.OUT=dest
    if wave=="summary":
        assert module is producers66
        save(dest/"summary.csv",list(module.summary()))
        return
    original=module.predict
    stream=module.anchors.stream
    captured={}
    current=None

    def observe(*args):
        nonlocal current
        for item in stream(*args):
            current=item[0]
            yield item
            assert current in captured

    def instrument(*args):
        result=original(*args)
        if module is producers66:
            masks=args[1]
            orders=result
        else:
            orders,masks,_=result
        assert current is not None and current not in captured
        assert tuple(orders)==module.ARMS and tuple(masks)==module.ARMS[1:]
        before=orders["distant"]
        receipt={}
        for arm,mask in masks.items():
            after=orders[arm]
            assert np.array_equal(after,worst(-after))
            assert mask.shape==after.shape==before.shape and np.all((after>=1)&(after<=len(before)))
            entered=(before>10)&(after<=10)
            dropped=(before<=10)&(after>10)
            assert not np.any(entered & ~mask) and not np.any(dropped & mask)
            receipt[arm]=(np.flatnonzero(mask),np.flatnonzero(entered),np.flatnonzero(dropped),
                          digest(mask),digest(after))
        captured[current]=receipt
        return result

    # Only the returned arrays are observed. Nothing here changes roots, paths or scores.
    try:
        module.anchors.stream=observe
        module.predict=instrument
        module.replay(wave,source)
    finally:
        module.anchors.stream=stream
        module.predict=original

    # Join to previously opened edits after the entire wave has been scored.
    edits=defaultdict(dict)
    for r in table(dest/f"{wave}-edits.csv"):
        key=r["issue"]
        i=int(r["id"])-1
        assert i>=0 and i not in edits[key]
        edits[key][i]=r
    proofs=indexed(table(dest/f"{wave}-proofs.csv"))
    extra=[]
    for row in table(dest/f"{wave}-reports.csv"):
        k=row["issue"]
        targets=edits.pop(k,{})
        proof=proofs.pop(k)
        assert len(targets)==int(row["labels"])
        for arm,(mask,enter,drop,h,order) in captured.pop(k).items():
            assert order==proof[arm] and len(mask)==int(row[arm+"N"])
            if module is producers66:
                assert h==proof[arm+"Mask"]
            marked=targets.keys() & set(mask)
            entry=targets.keys() & set(enter)
            lost=targets.keys() & set(drop)
            assert entry=={i for i,r in targets.items() if int(r["distant"])>10>=int(r[arm])}
            assert lost=={i for i,r in targets.items() if int(r["distant"])<=10<int(r[arm])}
            if arm==module.ARMS[1]:
                assert marked=={i for i,r in targets.items() if int(r["selected"])}
            extra.append(dict(wave=wave,issue=k,arm=arm,mask=h,marked=len(mask),
                              markedEdits=len(marked),markedIDs=" ".join(str(i+1) for i in sorted(marked)),
                              entered=len(enter),enteredEdits=len(entry),dropped=len(drop),
                              droppedEdits=len(lost)))
    assert not edits and not captured and not proofs
    out=dest/"counts"
    out.mkdir(exist_ok=True)
    save(out/(wave+".csv"),extra)


if __name__=="__main__":
    assert __debug__
    _,name,wave,dest,source=sys.argv
    replay({"producers66":producers66,"turns67":turns67}[name],wave,Path(dest),Path(source))
