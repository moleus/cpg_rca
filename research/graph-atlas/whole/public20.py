"""Export overlay counts only after successful full evaluation and public replay."""
import csv
import hashlib
from pathlib import Path
import sys

ROOT=Path("whole/results/twentieth")


def rows(path):
    with path.open() as f:
        return list(csv.DictReader(f))


def write(path,data):
    with path.open("w") as f:
        out=csv.DictWriter(f,fieldnames=data[0],lineterminator="\n")
        out.writeheader()
        out.writerows(data)


def export(dest,commit):
    assert __debug__ and (dest/"replay.commit").read_text().strip()==commit and len(commit)==40
    folder=ROOT/"variable-census"
    folder.mkdir(exist_ok=True)
    cases=rows(ROOT/"evaluation/cases.csv")
    direct=rows(ROOT/"evaluation/edits.csv")
    grades=rows(ROOT/"substance.csv")
    assert len(cases)==len(grades)==39
    for r,s in zip(cases,grades,strict=True):
        assert r["issue"]==s["issue"] and r["gold"]==s["labels"]
        assert sum(int(s[c]) for c in ("same","same_body","body_absent","uncertain","no_body"))==int(s["labels"])
        for order in ("registered","distant"):
            assert int(r[order+"_hit"])==int(int(s[order+"_hits"])>0)
            assert int(s[order+"_hits"])==sum(0<int(e[order])<=10 for e in direct if e["issue"]==r["issue"])
    for name in ("cases","loops","paths"):
        records=rows(dest/"variable-census"/(name+".csv"))
        if name=="cases":
            assert len(records)==78
        else:
            assert len(records)==sum(int(c["gold"]) for c in cases)*(2 if name=="loops" else 4)
            for r in records:
                r["method_hash"]=hashlib.sha256(r.pop("method").encode()).hexdigest()
                r.pop("points",None)
        write(folder/(name+".csv"),records)
    print("checked",len(cases),"reports and",len(direct),"mapped labels")


if __name__=="__main__":
    export(Path(sys.argv[1]),sys.argv[2])
