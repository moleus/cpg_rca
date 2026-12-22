"""Cross-check frame formats against the fixed mask, using local numbers only."""
import csv
import html
import lzma
from collections import Counter
from atlas.ninth import descriptions,wave
from atlas.raw_frames import positions,pattern
from whole.fit_audit import ROOT,table,indexed,save

T=ROOT/"twentyfirst"


def main():
    q=indexed(table(T/"quality.csv"))
    cases=indexed(table(T/"evaluation/cases.csv"))
    roots=indexed(table(T/"root-counts.csv"))
    texts=descriptions()
    assert q.keys()==roots.keys()==texts.keys()==cases.keys()
    edits={(r["issue"],r["id"]) for r in table(T/"evaluation/edits.csv")}
    names={k:set() for k in texts}
    with lzma.open(T/"methods.tsv.xz","rt") as f:
        for r in csv.reader(f,delimiter="\t"):
            if tuple(r[:2]) in edits:
                path,part=r[2].rsplit(":",1)
                names[r[0]].add((path.rsplit("/",1)[-1][:-5],part.split()[-1]))
    rows=[]
    for k,c in cases.items():
        matches=list(positions(texts[k]))
        body=html.unescape(html.unescape(texts[k]))
        fields=Counter()
        for pair,m in zip(matches,pattern.finditer(body),strict=True):
            if pair in names[k]:
                fmt="unknown" if not m[3] and "Unknown Source" in m[0] else "native" if not m[3] else "numbered" if ".java:" in m[0] else "file"
                fields[fmt]+=1
        assert int(bool(fields))==int(c["frame_gold"]),(k,fields,c["frame_gold"])
        rows.append(dict(issue=k,strict_lines=q[k]["frame_records"],observed=roots[k]["frames"],
                         stack=roots[k]["stack"],permissive=len(matches),target_pairs=len(names[k]&set(matches)),
                         **{x:fields[x] for x in ("numbered","file","unknown","native")}))
    save(T/"frame-formats.csv",rows)
    print(Counter((int(x["strict_lines"])>0,x["permissive"]>0,x["target_pairs"]>0) for x in rows))


if __name__=="__main__":
    assert __debug__ and wave=="twentyfirst"
    main()
