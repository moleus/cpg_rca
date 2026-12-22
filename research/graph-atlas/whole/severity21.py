"""Audit mixed level markers, without emitting message text or altering the extractor."""
from collections import Counter
import re
from atlas.ninth import descriptions,wave
from whole.body_signal import observe
from whole.fit_audit import ROOT,table,indexed,save

T=ROOT/"twentyfirst"
LEVEL=re.compile(r"\b(INFO|DEBUG|FATAL|ERROR|WARNING|WARN|TRACE)\b")


def main():
    q=indexed(table(T/"quality.csv"))
    l=indexed(table(T/"line-quality.csv"))
    texts=descriptions()
    assert q.keys()==l.keys()==texts.keys()
    rows=[]
    for k,(logs,headers,frames) in zip(texts,observe(list(texts.values())),strict=True):
        count=Counter()
        for line in logs:
            levels=LEVEL.findall(line[:180])
            assert levels
            first=levels[0] in ("ERROR","FATAL")
            anywhere=bool({"ERROR","FATAL"}.intersection(levels))
            count["first"]+=first
            count["anywhere"]+=anywhere
            if anywhere and not first:
                count[levels[0]]+=1
        assert len(logs)==int(l[k]["lines"])
        assert count["first"]==int(l[k]["errors"])
        assert count["anywhere"]==int(q[k]["accepted_error"])
        rows.append(dict(issue=k,**{a:count[a] for a in "first anywhere INFO DEBUG WARNING WARN TRACE".split()}))
    save(T/"severity.csv",rows)
    print([x for x in rows if x["first"]!=x["anywhere"]])


if __name__=="__main__":
    assert __debug__ and wave=="twentyfirst"
    main()
