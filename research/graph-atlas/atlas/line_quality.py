"""Observed channel inventory and controlled screen losses. No original text is exported."""
import gzip
import hashlib
import json
import os
import sys
from collections import Counter
from pathlib import Path

from .line_assess import DEV, OUT, ROOT, WAVES, check_seal, choice, index, rules, save, sign


def subsets(record):
    yield "all",record
    for channel in record:
        yield "without_"+channel,dict(record,**{channel:[]})
    yield "first",{k:v[:1] for k,v in record.items()}
    yield "logs_only",{k:v if k=="logs" else [] for k,v in record.items()}


def load():
    source = index(OUT/"sources.csv")
    audit = index(OUT/"audit.csv")
    archive = {(r["wave"],r["issue"]):r["any"] for r in choice.read(Path("results/archive-cases.csv"))}
    for w in WAVES:
        graphs = {r["issue"]:r for r in choice.read(ROOT/w/"graphs.csv") if r["view"]=="all"}
        for k,r in source.items():
            if w!=r["wave"]:
                continue
            g = graphs[k]
            assert g["roots_sha256"]==r["roots"] and g["manifest"]==r["manifest"]
            record = json.loads(gzip.decompress((Path(os.environ["OUTPUT"])/w/(k+".gz")).read_bytes()))
            assert hashlib.sha256(json.dumps(record,sort_keys=True).encode()).hexdigest()==r["observed"]
            info = dict(wave=w,issue=k,repo=r["repo"],overlap=archive[w,k] if w!=DEV else "",
                        **{name:len(record[name]) for name in ("logs","headers","frames","extra")})
            for name in ["observed","absent","ambiguous","unique","matchedLines"]:
                info[name]=int(g["extra_"+name] or 0)
            assert info["observed"]==info["absent"]+info["unique"]+info["ambiguous"]
            assert info["matchedLines"]<=info["unique"] and bool(info["matchedLines"])==bool(int(g["extra_rawLines"] or 0))
            info.update(logger=int(g["logs"] or 0),calls=int(g["frameCalls"] or 0))
            for view,sub in subsets(record):
                frames,pairs = rules.screen(sub)
                info[view+"_frames"],info[view+"_pairs"]=len(frames),len(pairs)
            assert info["all_frames"]==int(audit[k]["frames"]) and info["all_pairs"]==int(audit[k]["pairs"])
            yield info


def summary(rows):
    for group,part in [
        ("transfer",[r for r in rows if r["wave"]!=DEV]),
        ("no_archive",[r for r in rows if r["overlap"]=="0"]),
        ("development",[r for r in rows if r["wave"]==DEV])]:
        blocks = Counter()
        for r in part:
            blocks[r["repo"]] += int(r["matchedLines"]>0)-int(r["observed"]>0)
        base = dict(group=group,n=len(part),projects=len(blocks))
        for name in list(part[0])[4:]:
            yield dict(**base,endpoint=name,reports=sum(r[name]>0 for r in part),
                       count=sum(r[name] for r in part),p_project=sign(blocks) if name=="matchedLines" else "")
        for a,b in [("logs","frames"),("logger","calls")]:
            for x in (0,1):
                for y in (0,1):
                    yield dict(**base,endpoint=f"{a}{x}_{b}{y}",
                               reports=sum(bool(r[a])==x and bool(r[b])==y for r in part),count="",p_project="")


if __name__=="__main__":
    check_seal(sys.argv[1])
    rows = list(load())
    assert len(rows)==238
    save("channels",rows)
    save("availability",list(summary(rows)))
